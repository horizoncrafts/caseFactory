"""Build, verify and safely upgrade a standalone Case Factory case."""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

import yaml

from scripts import demo_data
from scripts.check_references import check_references
from scripts.version import CACHES, LIBRARY, check_version

ROOT = LIBRARY.parent
TEMPLATE = ROOT / "cases/_template"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HTTP = build_opener(ProxyHandler({}))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    require(isinstance(value, str) and SLUG.fullmatch(value) and len(value) <= 63,
            f"expected a lowercase slug of at most 63 characters, got {value!r}")
    return value


def read_yaml(path):
    value = yaml.safe_load(path.read_text())
    require(isinstance(value, dict), f"{path}: expected a YAML mapping")
    return value


def write_yaml(path, value):
    path.write_text(yaml.safe_dump(value, sort_keys=False))


def copy_tree(source, target):
    require(not source.is_symlink() and not any(p.is_symlink() for p in source.rglob("*")),
            f"{source}: symlinks are not allowed in standalone cases")
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(
        *CACHES, "*.pyc", "*.pyo", "*.duckdb", "*.wal", ".DS_Store"))


def manifest(path):
    return read_yaml(path / "mockup.yaml")


def host_port(service, item):
    [mapping] = item["ports"]
    parts = str(mapping).split(":")
    require(len(parts) in (2, 3) and parts[-1] == "8000"
            and (len(parts) == 2 or parts[0] == "127.0.0.1"),
            f"{service}: expected [127.0.0.1:]HOST_PORT:8000")
    port = int(parts[-2])
    require(1 <= port <= 65535, f"{service}: invalid host port {port}")
    return port


def check_layout(case: Path):
    cfg = read_yaml(case / "case.yaml")
    compose = read_yaml(case / "compose.yaml")
    require(slug(case.name) == cfg["name"] == compose["name"], f"{case}: inconsistent case name")
    require((case / "scenario.md").is_file() and (case / "README.md").is_file(),
            f"{case}: missing scenario or README")
    require(not case.is_symlink() and not any(p.is_symlink() for p in case.rglob("*")),
            f"{case}: copies must be standalone")
    services = compose["services"]
    require(isinstance(services, dict) and services, f"{case}: expected at least one service")
    for folder in ("mockups", "data"):
        require({p.name for p in (case / folder).iterdir() if p.is_dir()} == set(services),
                f"{case}: {folder}/ does not match Compose services")
    ports = set()
    for name, item in services.items():
        slug(name)
        mockup = case / "mockups" / name
        require(item["build"] == f"./mockups/{name}" and (mockup / "Dockerfile").is_file(),
                f"{name}: Compose must build the copied mockup")
        require(f"./data/{name}:/data:ro" in item["volumes"],
                f"{name}: Compose must mount case data read-only at /data")
        digest, _, notes = (mockup / "VERSION").read_text().partition("\n")
        require(re.fullmatch(r"[a-f0-9]{12}", digest), f"{mockup}: invalid VERSION")
        if not notes.strip():
            check_version(mockup)
        spec = manifest(mockup)
        require(spec["name"] == name, f"{mockup}: manifest name does not match service")
        data_dir = case / "data" / name
        files = {path.name for path in data_dir.glob("*.json") if path.is_file()}
        require(files == {f"{entity}.json" for entity in spec["entities"]},
                f"{name}: data files do not match manifest entities")
        for file in sorted(files):
            require(isinstance(json.loads((data_dir / file).read_text()), list),
                    f"{data_dir / file}: expected a JSON array")
        port = host_port(name, item)
        require(port not in ports, f"{case}: duplicate host port {port}")
        ports.add(port)
    check_references(case)
    if profile := cfg.get("demo_profile"):
        require(profile in demo_data.PROFILES, f"{case}: unknown demo profile {profile}")
        read = lambda service, entity: json.loads((case / "data" / service / f"{entity}.json").read_text())
        demo_data.validate_demo(read("hubspot", "contacts"), read("stripe", "customers"),
                                read("stripe", "invoices"))
    return services


def run(cmd, *, cwd=None, env=None, check=True, timeout=None):
    return subprocess.run(cmd, cwd=cwd, env=env, check=check, timeout=timeout)


def get_json(url, token=None):
    request = Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    with HTTP.open(request, timeout=3) as response:
        return json.load(response)


def smoke(case, name, url, token="case-factory-test"):
    mockup = case / "mockups" / name
    spec = manifest(mockup)
    data = {entity: json.loads((case / "data" / name / f"{entity}.json").read_text())
            for entity in spec["entities"]}
    require(get_json(f"{url}/__mockup/health") == {"status": "ok"}, f"{name}: unhealthy service")
    info = get_json(f"{url}/__mockup/info")
    expected = {"name": name, "service": spec["service"],
                "version": (mockup / "VERSION").read_text().splitlines()[0],
                "default_api_version": spec["default_api_version"], "api_versions": spec["api_versions"],
                "entities": {entity: len(rows) for entity, rows in data.items()}}
    require(info == expected, f"{name}: unexpected discovery response: {info!r}")
    for entity, entity_spec in spec["entities"].items():
        path = entity_spec.get("list_path", f"/{spec['default_api_version']}/{entity}")
        response = get_json(f"{url}{path}?limit=2", token)
        rows = response[spec.get("list_key", "results")]
        visible = {r[entity_spec.get("id_field", "id")]: r
                   for r in data[entity] if not r.get("archived")}
        require(len(rows) == min(2, len(visible)) and all(
            row == visible.get(row[entity_spec.get("id_field", "id")]) for row in rows
        ), f"{name}.{entity}: list response doesn't match case data")
    print(f"{case.name}/{name}: live health, discovery and list payloads OK {expected['entities']}", flush=True)


@contextmanager
def native_server(case, name, token):
    env = dict(os.environ, MOCKUP_DATA_DIR=str(case / "data" / name), MOCKUP_TOKEN=token)
    with tempfile.TemporaryFile() as logs:
        # --port 0 lets the kernel allocate a free port; never touch another case's servers.
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "--factory", "app.main:create_app",
                                 "--host", "127.0.0.1", "--port", "0"],
                                cwd=case / "mockups" / name, env=env, stdout=logs, stderr=logs)
        try:
            deadline = time.monotonic() + 15
            while proc.poll() is None and time.monotonic() < deadline:
                # pread keeps the child process's logfile position unchanged.
                output = os.pread(logs.fileno(), 65536, 0).decode(errors="replace")
                if match := re.search(r"Uvicorn running on (http://127\.0\.0\.1:[0-9]+)", output):
                    yield match.group(1)
                    break
                time.sleep(0.05)
            else:
                raise ValueError(f"{name}: Uvicorn did not become ready\n"
                                 + os.pread(logs.fileno(), 65536, 0).decode(errors="replace"))
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def native_smoke(case, services):
    token = "case-factory-test"
    with ExitStack() as stack:
        urls = {name: stack.enter_context(native_server(case, name, token)) for name in services}
        for name, url in urls.items():
            smoke(case, name, url, token)


def compose_smoke(case, services):
    docker = shutil.which("docker")
    require(docker is not None, "Docker is required for Compose verification; use --native for a host-only check")
    command = [docker, "compose", "-p", f"case-check-{uuid4().hex[:12]}"]
    run([*command, "config", "--quiet"], cwd=case, timeout=30)
    failed = True
    try:
        run([*command, "up", "--build", "--wait", "--wait-timeout", "90"], cwd=case, timeout=600)
        for name, item in services.items():
            env = item.get("environment", {})
            token = env.get("MOCKUP_TOKEN", "case-factory-test") if isinstance(env, dict) else next(
                (line.partition("=")[2] for line in env if line.startswith("MOCKUP_TOKEN=")),
                "case-factory-test",
            )
            smoke(case, name, f"http://127.0.0.1:{host_port(name, item)}", token or "case-factory-test")
        failed = False
    finally:
        if failed:
            run([*command, "logs", "--no-color", "--tail", "60"], cwd=case, check=False, timeout=30)
        run([*command, "down"], cwd=case, check=not failed, timeout=60)


def verify(case: Path, *, native=False):
    services = check_layout(case)
    for service in services:
        env = dict(os.environ, MOCKUP_DATA_DIR=str(case / "data" / service), RUNTIME__DLTHUB_TELEMETRY="false")
        run([sys.executable, "-m", "pytest", "-q", "--tb=short"], cwd=case / "mockups" / service,
            env=env, timeout=180)
    (native_smoke if native else compose_smoke)(case, services)
    result = "native Uvicorn (Docker not checked)" if native else "Docker Compose"
    print(f"{case}: VERIFIED with {result}", flush=True)


def snapshots(services, target, library=LIBRARY / "mockups"):
    for name in services:
        slug(name)
        source = library / name
        check_version(source)
        copy_tree(source, target / name)
        check_version(target / name)


def write_case(target, *, description, scenario, links, data, ports, profile=None):
    target.mkdir()
    mockups, data_root = target / "mockups", target / "data"
    mockups.mkdir()
    data_root.mkdir()
    snapshots(data, mockups)
    config = {"name": target.name, "description": description, "cross_references": links}
    if profile is not None:
        config["demo_profile"] = profile
    write_yaml(target / "case.yaml", config)
    (target / "scenario.md").write_text(scenario.rstrip() + "\n")
    lines = [f"# {target.name}", "", description, "", "[Scenario and data assumptions](scenario.md)",
             "", "Run `docker compose up --build` from this directory. No repo or Python needed on the host.",
             "Use any nonempty bearer token unless you set `MOCKUP_TOKEN` in the Compose environment.",
             "", "| Service | Base URL | Sample list path |", "|---|---|---|"]
    compose = {}
    for service, entities in data.items():
        (data_root / service).mkdir()
        spec = manifest(mockups / service)
        require(set(entities) == set(spec["entities"]), f"{service}: data entities don't match manifest")
        port = ports[service]
        compose[service] = {"build": f"./mockups/{service}", "ports": [f"127.0.0.1:{port}:8000"],
                            "volumes": [f"./data/{service}:/data:ro"]}
        for entity, rows in entities.items():
            (data_root / service / f"{entity}.json").write_text(json.dumps(rows, indent=2) + "\n")
        entity, sample = next(iter(spec["entities"].items()))
        path = sample.get("list_path", f"/{spec['default_api_version']}/{entity}")
        lines.append(f"| {spec['service']} | http://127.0.0.1:{port} | `{path}` |")
    first = next(iter(data))
    spec = manifest(mockups / first)
    entity, example = next(iter(spec["entities"].items()))
    path = example.get("list_path", f"/{spec['default_api_version']}/{entity}")
    lines += ["", "```sh", f"curl -H 'Authorization: Bearer demo' 'http://127.0.0.1:{ports[first]}{path}?limit=2'",
              "docker compose down", "```", "", "Every service exposes `/__mockup/health` and `/__mockup/info`.",
              "The tests and original version hashes are included in each copied mockup."]
    (target / "README.md").write_text("\n".join(lines) + "\n")
    write_yaml(target / "compose.yaml", {"name": target.name, "services": compose})
    check_layout(target)


def build(target, *, native=False, verify_case=verify, **kwargs):
    require(not target.exists() and not target.is_symlink(), f"{target}: case already exists")
    with tempfile.TemporaryDirectory(prefix=".case-build-", dir=target.parent) as temp:
        stage = Path(temp) / target.name
        write_case(stage, **kwargs)
        verify_case(stage, native=native)
        require(not target.exists() and not target.is_symlink(), f"{target}: created during staging")
        stage.rename(target)
    return target


def user_spec(spec_path, port_base=None):
    config = read_yaml(spec_path)
    root = spec_path.parent
    scenario = (root / config["scenario_file"]).read_text()
    services = config["services"]
    require(isinstance(services, dict) and services, "spec needs a nonempty services mapping")
    data, ports = {}, {}
    for offset, (service, spec) in enumerate(services.items()):
        slug(service)
        source = root / spec["data_dir"]
        files = sorted(source.glob("*.json"))
        require(source.is_dir() and files, f"{service}: no JSON data under {source}")
        data[service] = {file.stem: json.loads(file.read_text()) for file in files}
        ports[service] = port_base + offset if port_base is not None else spec.get(
            "port", manifest(LIBRARY / "mockups" / service)["port"])
    return dict(description=config["description"], scenario=scenario, links=config["cross_references"],
                data=data, ports=ports)


def case_fingerprint(case):
    return {
        p.relative_to(case).as_posix(): ("symlink", os.readlink(p)) if p.is_symlink()
        else ("file", p.stat().st_mode, hashlib.sha256(p.read_bytes()).digest()) if p.is_file()
        else ("dir", p.stat().st_mode)
        for p in case.rglob("*") if not CACHES.intersection(p.relative_to(case).parts)
    }


def upgrade(case, services, *, native=False, verify_case=verify, library=LIBRARY / "mockups"):
    require(len(services) == len(set(services)) and bool(services), "specify distinct services to upgrade")
    check_layout(case)
    original_state = case_fingerprint(case)
    changes = {}
    for name in services:
        current = case / "mockups" / slug(name)
        old = check_version(current)
        new = check_version(library / name)
        if old != new:
            history = re.findall(r"^## ([a-f0-9]{12})(?:\s|$)",
                                 (library / name / "CHANGELOG.md").read_text(), re.MULTILINE)
            require(old in history and new in history and history.index(new) < history.index(old),
                    f"{name}: library history does not establish an upgrade from {old} to {new}; "
                    "review the differences with the upgrade skill")
            changes[name] = (old, new)
    if not changes:
        print(f"{case.name}: requested versions already match")
        return changes
    with tempfile.TemporaryDirectory(prefix=".case-upgrade-", dir=case.parent) as temp:
        stage = Path(temp) / case.name
        copy_tree(case, stage)
        for name in changes:
            old_copy = stage / "mockups" / name
            new_copy = library / name
            require(case_fingerprint(old_copy / "data_schema") == case_fingerprint(new_copy / "data_schema"),
                    f"{name}: schema changed; stage the documented migration with the upgrade skill")
            shutil.rmtree(old_copy)
        snapshots(changes, stage / "mockups", library)
        verify_case(stage, native=native)
        require(case_fingerprint(case) == original_state, f"{case} changed during staged verification")
        # Replace only selected mockups, not case data, other services or Compose overrides.
        rollback = Path(temp) / "backup"
        rollback.mkdir()
        replaced = []
        try:
            for name in changes:
                original = case / "mockups" / name
                original.rename(rollback / name)
                replaced.append(name)
                (stage / "mockups" / name).rename(original)
            check_layout(case)
        except BaseException:
            for name in reversed(replaced):
                original = case / "mockups" / name
                if original.exists():
                    original.rename(stage / "mockups" / name)
                (rollback / name).rename(original)
            raise
    for name, (old, new) in changes.items():
        print(f"{case.name}/{name}: {old} -> {new}")
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("build", "verify", "upgrade"):
        sub = commands.add_parser(command)
        sub.add_argument("case", help="Case slug under cases/, or path to a standalone case")
        sub.add_argument("--native", action="store_true", help="Run Uvicorn instead of Docker for the smoke test")
        if command == "build":
            spec = sub.add_mutually_exclusive_group(required=True)
            spec.add_argument("--demo", choices=sorted(demo_data.PROFILES))
            spec.add_argument("--spec", type=Path, help="YAML case specification")
            sub.add_argument("--port-base", type=int, help="First published host port")
        elif command == "upgrade":
            sub.add_argument("services", nargs="+")
    args = parser.parse_args()
    case = Path(args.case)
    case = (ROOT / "cases" / case if case.parent == Path(".") and not args.case.startswith("./") else case).absolute()
    try:
        if args.command == "build":
            slug(case.name)
            if args.demo:
                profile = demo_data.PROFILES[args.demo]
                data = demo_data.dataset(args.demo)
                start = args.port_base if args.port_base is not None else {
                    "northstar-saas": 8111, "harbor-learning": 8121}[args.demo]
                inputs = dict(description=profile["description"], scenario=demo_data.scenario(args.demo),
                              links=demo_data.LINKS, data=data,
                              ports={name: start + index for index, name in enumerate(data)}, profile=args.demo)
            else:
                inputs = user_spec(args.spec, args.port_base)
            print(f"Built {build(case, native=args.native, **inputs)}")
        elif args.command == "verify":
            verify(case, native=args.native)
        else:
            upgrade(case, args.services, native=args.native)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError, subprocess.SubprocessError, URLError) as exc:
        parser.exit(1, f"case-factory: {exc}\n")


if __name__ == "__main__":
    main()
