"""Check case.yaml links between the copied mockups' JSON datasets."""

import json
import sys
from functools import cache
from pathlib import Path

import yaml


def values_at(value, fields):
    if isinstance(value, list):
        for item in value:
            yield from values_at(item, fields)
    elif fields and isinstance(value, dict):
        yield from values_at(value.get(fields[0]), fields[1:])
    elif not fields and value is not None and not isinstance(value, dict):
        yield value


def check_references(case: Path) -> None:
    @cache
    def records(mockup, entity):
        root = case / "mockups" / mockup
        manifest = yaml.safe_load((root / "mockup.yaml").read_text())
        if entity not in manifest["entities"]:
            raise ValueError(f"unknown entity {mockup}.{entity}")
        path = case / "data" / mockup / f"{entity}.json"
        rows = json.loads(path.read_text())
        if not isinstance(rows, list):
            raise ValueError(f"{path}: expected a JSON array")
        return rows

    def values(path):
        parts = path.split(".") if isinstance(path, str) else []
        if len(parts) < 3 or not all(parts) or "/" in path:
            raise ValueError(f"expected mockup.entity.field, got {path!r}")
        mockup, entity, *fields = parts
        return set(values_at(records(mockup, entity), fields))

    config = yaml.safe_load((case / "case.yaml").read_text())
    rules = config["cross_references"]
    if not isinstance(rules, list):
        raise ValueError("cross_references must be a list")
    for rule in rules:
        source, target = rule["from"], rule["to"]
        found = values(source)
        if not found:
            raise ValueError(f"{source}: no source values to check")
        missing = found - values(target)
        if missing:
            sample = sorted(missing, key=str)[:5]
            raise ValueError(f"{source} -> {target}: {len(missing)} missing, including {sample!r}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_references.py CASE_DIRECTORY")
    try:
        check_references(Path(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        raise SystemExit(f"{sys.argv[1]}: {exc}")
