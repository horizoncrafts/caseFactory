import os
import re
import shutil
from pathlib import Path

import yaml

from scripts.check_references import check_references
from scripts.version import check_version

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "cases/_template"


def check_layout(case: Path):
    config = yaml.safe_load((case / "case.yaml").read_text())
    compose = yaml.safe_load((case / "compose.yaml").read_text())
    assert config["name"] == compose["name"] == case.name
    assert (case / "scenario.md").is_file() and (case / "README.md").is_file()
    assert not any(p.is_symlink() for p in case.rglob("*")), f"{case}: copies must be standalone"
    services = compose["services"]
    assert services, f"{case}: no services"
    for folder in ("mockups", "data"):
        assert {p.name for p in (case / folder).iterdir() if p.is_dir()} == set(services)

    ports = set()
    for name, service in services.items():
        mockup = case / "mockups" / name
        assert service["build"] == f"./mockups/{name}"
        assert (mockup / "Dockerfile").is_file()
        assert f"./data/{name}:/data:ro" in service["volumes"]
        digest, _, notes = (mockup / "VERSION").read_text().partition("\n")
        assert re.fullmatch(r"[0-9a-f]{12}", digest), name
        if not notes.strip():
            check_version(mockup)
        manifest = yaml.safe_load((mockup / "mockup.yaml").read_text())
        files = {p.name for p in (case / "data" / name).glob("*.json") if p.is_file()}
        assert files == {f"{entity}.json" for entity in manifest["entities"]}, name
        [mapping] = service["ports"]
        host, container = mapping.split(":")[-2:]
        assert container == "8000" and 1 <= int(host) <= 65535
        assert int(host) not in ports, f"duplicate host port {host}"
        ports.add(int(host))
    check_references(case)


def test_cases():
    if target := os.environ.get("CASE_DIR"):
        case = Path(target)
        check_layout(case)
        if os.environ.get("CASE_COMPOSE_RUNNING") == "1":
            check_running_case(case)
        return
    for case in TEMPLATE.parent.iterdir():
        if case.is_dir() and case != TEMPLATE and not case.name.startswith("."):
            check_layout(case)


def test_populate_template(tmp_path):
    case = tmp_path / "replace-me"
    shutil.copytree(TEMPLATE, case)
    compose = yaml.safe_load((case / "compose.yaml").read_text())
    assert compose["services"] == {}
    check_references(case)
    example = ROOT / "library/_template"
    shutil.copytree(example, case / "mockups/example",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".venv"))
    shutil.copytree(example / "templates", case / "data/example")
    compose["services"]["example"] = {
        "build": "./mockups/example",
        "ports": ["127.0.0.1:8100:8000"],
        "volumes": ["./data/example:/data:ro"],
    }
    (case / "compose.yaml").write_text(yaml.safe_dump(compose))
    check_layout(case)


def check_running_case(case):
    """Smoke-test the case started by verify_case.sh --compose."""
    import json
    from urllib.request import ProxyHandler, Request, build_opener

    services = yaml.safe_load((case / "compose.yaml").read_text())["services"]
    http = build_opener(ProxyHandler({}))

    for name, service in services.items():
        [mapping] = service["ports"]
        url = f"http://127.0.0.1:{mapping.split(':')[-2]}"
        mockup = case / "mockups" / name
        manifest = yaml.safe_load((mockup / "mockup.yaml").read_text())
        data = {entity: json.loads((case / "data" / name / f"{entity}.json").read_text())
                for entity in manifest["entities"]}

        def get(path):
            env = service.get("environment", {})
            if isinstance(env, list):
                env = dict(item.split("=", 1) for item in env if "=" in item)
            token = env.get("MOCKUP_TOKEN") or "case-check"
            request = Request(url + path, headers={"Authorization": f"Bearer {token}"})
            with http.open(request, timeout=5) as response:
                return json.load(response)

        assert get("/__mockup/health") == {"status": "ok"}
        info = get("/__mockup/info")
        assert info["name"] == name
        assert info["version"] == (mockup / "VERSION").read_text().splitlines()[0]
        assert info["entities"] == {entity: len(rows) for entity, rows in data.items()}
        for entity, spec in manifest["entities"].items():
            path = spec.get("list_path", f"/{manifest['default_api_version']}/{entity}")
            rows = get(f"{path}?limit=2")[manifest.get("list_key", "results")]
            visible = [record for record in data[entity] if not record.get("archived")]
            assert len(rows) == min(2, len(visible)) and all(record in visible for record in rows)
