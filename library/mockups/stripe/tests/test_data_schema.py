"""Layer 1: the data files are valid, and the loader rejects bad data."""

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.mockup import SCHEMA_DIR
from app.store import DataError, Store


def _write_dataset(target: Path, dataset: dict[str, list[dict[str, Any]]]) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    for entity, records in dataset.items():
        (target / f"{entity}.json").write_text(json.dumps(records))
    return target


def test_every_record_matches_its_schema(manifest, dataset):
    problems = []
    for entity in manifest["entities"]:
        schema = json.loads((SCHEMA_DIR / f"{entity}.schema.json").read_text())
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        for index, record in enumerate(dataset[entity]):
            problems += [f"{entity}[{index}]: {error.message}" for error in validator.iter_errors(record)]
    assert not problems, "\n".join(problems)


def test_schemas_are_valid_json_schema(manifest):
    for entity in manifest["entities"]:
        Draft202012Validator.check_schema(json.loads((SCHEMA_DIR / f"{entity}.schema.json").read_text()))


def test_store_loads_data_dir(manifest, data_dir, dataset):
    store = Store.load(manifest, data_dir, SCHEMA_DIR)
    for entity in manifest["entities"]:
        assert store.count(entity) == len(dataset[entity])


def test_store_rejects_dangling_references(manifest, dataset, tmp_path):
    broken = {entity: [dict(r) for r in records] for entity, records in dataset.items()}
    checked = 0
    for entity, spec in manifest["entities"].items():
        for field in spec.get("references") or {}:
            record = next((r for r in broken[entity] if r.get(field) is not None), None)
            if record is None:
                continue
            record[field] = ["does-not-exist"] if isinstance(record[field], list) else "does-not-exist"
            checked += 1
    if not checked:
        pytest.skip("dataset has no references to break")
    with pytest.raises(DataError, match="points to missing"):
        Store.load(manifest, _write_dataset(tmp_path, broken), SCHEMA_DIR)


def test_store_rejects_invalid_records(manifest, dataset, tmp_path):
    entity = next(iter(manifest["entities"]))
    broken = dict(dataset) | {entity: [*dataset[entity], {"unexpected": True}]}
    with pytest.raises(DataError):
        Store.load(manifest, _write_dataset(tmp_path, broken), SCHEMA_DIR)


def test_store_rejects_duplicate_ids(manifest, dataset, tmp_path):
    entity = next((e for e in manifest["entities"] if dataset[e]), None)
    if entity is None:
        pytest.skip("dataset is empty")
    broken = dict(dataset) | {entity: [*dataset[entity], dataset[entity][0]]}
    with pytest.raises(DataError, match="duplicate"):
        Store.load(manifest, _write_dataset(tmp_path, broken), SCHEMA_DIR)


def test_missing_file_is_not_an_empty_dataset(manifest, dataset, tmp_path):
    directory = _write_dataset(tmp_path, dataset)
    (directory / f"{next(iter(dataset))}.json").unlink()
    with pytest.raises(DataError, match="missing data file"):
        Store.load(manifest, directory, SCHEMA_DIR)
