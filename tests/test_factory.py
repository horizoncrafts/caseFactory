import json

import pytest

from scripts import case_factory as factory
from scripts.demo_data import LINKS, PROFILES, dataset, scenario
from scripts.version import content_hash


def generate(target, **extra):
    name = "northstar-saas"
    opts = dict(description=PROFILES[name]["description"], scenario=scenario(name), links=LINKS,
                data=dataset(name), ports={"hubspot": 8111, "stripe": 8112}, profile=name,
                verify_case=lambda stage, **kwargs: factory.check_layout(stage))
    return factory.build(target, native=True, **(opts | extra))


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_checked_in_case_reproduces_exactly(tmp_path, name):
    checked_in = factory.ROOT / "cases" / name
    target = tmp_path / name
    config = factory.read_yaml(checked_in / "compose.yaml")
    generate(target, description=PROFILES[name]["description"], scenario=scenario(name),
             data=dataset(name), profile=name,
             ports={service: factory.host_port(service, spec) for service, spec in config["services"].items()})
    assert factory.case_fingerprint(target) == factory.case_fingerprint(checked_in)


def test_failed_build_does_not_publish_or_reuse_existing_directory(tmp_path):
    target = tmp_path / "test-case"

    def fail(stage, **kwargs):
        assert factory.check_layout(stage)
        raise ValueError("verification rejected the staged case")

    with pytest.raises(ValueError, match="verification rejected"):
        generate(target, verify_case=fail)
    assert not list(tmp_path.iterdir())
    generate(target)
    state = factory.case_fingerprint(target)
    with pytest.raises(ValueError, match="already exists"):
        generate(target)
    assert factory.case_fingerprint(target) == state


def test_bad_identity_pair_cannot_publish(tmp_path):
    data = dataset("northstar-saas")
    first = data["stripe"]["customers"][0]
    first["email"] = data["stripe"]["customers"][1]["email"]
    with pytest.raises(ValueError, match="same contact"):
        generate(tmp_path / "bad-link", data=data)
    assert not list(tmp_path.iterdir())


def make_update(repo, case, *, schema_change=False, correct_history=True):
    orig = case / "mockups" / "hubspot"
    src = repo / "hubspot"
    factory.copy_tree(orig, src)
    old = (orig / "VERSION").read_text().strip()
    if schema_change:
        path = src / "data_schema" / "contacts.schema.json"
        value = json.loads(path.read_text())
        value["properties"]["id"]["maxLength"] = 20
        path.write_text(json.dumps(value))
    else:
        (src / "README.md").write_text("New library docs.\n")
    new = content_hash(src)
    (src / "VERSION").write_text(f"{new}\n")
    order = [new, old] if correct_history else [old, new]
    (src / "CHANGELOG.md").write_text("\n".join(f"## {digest}\n" for digest in order))
    return old, new


def test_upgrade_only_applies_verified_snapshot(tmp_path):
    case = generate(tmp_path / "test-case")
    library = tmp_path / "lib"
    old, new = make_update(library, case)
    before = factory.case_fingerprint(case)
    before_data = factory.case_fingerprint(case / "data")

    def fail(stage, **kwargs):
        assert (stage / "mockups/hubspot/VERSION").read_text().strip() == new
        assert factory.case_fingerprint(stage / "data") == before_data
        raise ValueError("staged contract failed")

    with pytest.raises(ValueError, match="staged contract failed"):
        factory.upgrade(case, ["hubspot"], native=True, library=library, verify_case=fail)
    assert factory.case_fingerprint(case) == before

    def pass_stage(stage, **kwargs):
        assert factory.check_layout(stage)
        assert factory.case_fingerprint(stage / "data") == before_data

    assert factory.upgrade(case, ["hubspot"], native=True, library=library, verify_case=pass_stage) == {
        "hubspot": (old, new)
    }
    assert factory.case_fingerprint(case / "data") == before_data
    after = factory.case_fingerprint(case)
    assert {key for key in after if after[key] != before.get(key)} == {
        "mockups/hubspot/README.md", "mockups/hubspot/CHANGELOG.md", "mockups/hubspot/VERSION",
    }


@pytest.mark.parametrize("problem", ["annotation", "schema", "history", "concurrent-edit"])
def test_upgrade_refuses_unsafe_replacements(tmp_path, problem):
    case = generate(tmp_path / "test-case")
    library = tmp_path / "lib"
    make_update(library, case, schema_change=problem == "schema", correct_history=problem != "history")
    orig = case / "mockups/hubspot/VERSION"
    if problem == "annotation":
        orig.write_text(orig.read_text() + "Local edits: customer-specific handling\n")
    version = orig.read_text()

    def verify_stage(stage, **kwargs):
        assert problem == "concurrent-edit"
        (case / "scenario.md").write_text("Concurrent author edit\n")

    with pytest.raises(ValueError, match={
        "annotation": "review local edits", "schema": "schema changed",
        "history": "does not establish an upgrade", "concurrent-edit": "changed during staged verification",
    }[problem]):
        factory.upgrade(case, ["hubspot"], native=True, library=library, verify_case=verify_stage)
    assert orig.read_text() == version
    if problem == "concurrent-edit":
        assert (case / "scenario.md").read_text() == "Concurrent author edit\n"


def test_external_case_spec_uses_data_and_local_paths(tmp_path):
    data = dataset("northstar-saas")
    (tmp_path / "crm").mkdir()
    (tmp_path / "scenario.md").write_text("A synthetic CRM project.\n")
    for entity, rows in data["hubspot"].items():
        (tmp_path / "crm" / f"{entity}.json").write_text(json.dumps(rows))
    path = tmp_path / "spec.yaml"
    factory.write_yaml(path, {"description": "Small CRM case", "scenario_file": "scenario.md",
                              "cross_references": [], "services": {"hubspot": {"data_dir": "crm"}}})
    spec = factory.user_spec(path, port_base=8199)
    target = tmp_path / "external"
    factory.build(target, native=True, verify_case=lambda path, **kwargs: factory.check_layout(path), **spec)
    assert factory.check_layout(target)["hubspot"]["ports"] == ["127.0.0.1:8199:8000"]
    assert spec["data"] == {"hubspot": data["hubspot"]}
