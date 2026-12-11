"""In-memory store seeded from the data directory at startup. Writes are never persisted."""

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

Record = dict[str, Any]


class DataError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("Invalid mockup data:\n" + "\n".join(f"- {p}" for p in problems))
        self.problems = problems


class Store:
    def __init__(self, entities: dict[str, dict[str, Record]]):
        self._entities = entities

    @classmethod
    def load(cls, manifest: dict[str, Any], data_dir: Path, schema_dir: Path) -> "Store":
        problems: list[str] = []
        entities: dict[str, dict[str, Record]] = {}

        for name, spec in manifest["entities"].items():
            id_field = spec.get("id_field", "id")
            schema = json.loads((schema_dir / f"{name}.schema.json").read_text())
            validator = Draft202012Validator(schema, format_checker=FormatChecker())
            by_id: dict[str, Record] = {}
            for index, record in enumerate(_read_records(data_dir / f"{name}.json", problems)):
                for error in validator.iter_errors(record):
                    location = "/".join(str(p) for p in error.absolute_path) or "<record>"
                    problems.append(f"{name}[{index}] {location}: {error.message}")
                if not isinstance(record, dict) or record.get(id_field) is None:
                    continue
                key = str(record[id_field])
                if key in by_id:
                    problems.append(f"{name}[{index}]: duplicate {id_field} {key!r}")
                by_id[key] = record
            entities[name] = by_id

        for name, spec in manifest["entities"].items():
            for field, target in (spec.get("references") or {}).items():
                for key, record in entities[name].items():
                    values = record.get(field)
                    if values is None:
                        continue
                    for value in values if isinstance(values, list) else [values]:
                        if str(value) not in entities[target]:
                            problems.append(f"{name} {key!r}: {field} points to missing {target} {value!r}")

        if problems:
            raise DataError(problems)
        return cls(entities)

    @property
    def entity_names(self) -> list[str]:
        return list(self._entities)

    def all(self, entity: str) -> list[Record]:
        return list(self._entities[entity].values())

    def get(self, entity: str, record_id: str) -> Record | None:
        return self._entities[entity].get(str(record_id))

    def count(self, entity: str) -> int:
        return len(self._entities[entity])

    def update(self, entity: str, record_id: str, changes: Record) -> Record:
        record = self._entities[entity][str(record_id)]
        record.update(changes)
        return record


def _read_records(path: Path, problems: list[str]) -> list[Any]:
    if not path.exists():
        return []
    try:
        records = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        problems.append(f"{path.name}: invalid JSON ({exc})")
        return []
    if not isinstance(records, list):
        problems.append(f"{path.name}: expected a JSON array of records")
        return []
    return records
