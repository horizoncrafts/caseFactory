from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import dlt
from dlt.common.normalizers.naming.snake_case import NamingConvention

_naming = NamingConvention()


def make_pipeline(name: str, workdir: Path) -> dlt.Pipeline:
    """Pipeline that loads into a throwaway DuckDB file and keeps its state under `workdir`."""
    return dlt.pipeline(
        pipeline_name=name,
        pipelines_dir=str(workdir / "pipelines"),
        destination=dlt.destinations.duckdb(str(workdir / f"{name}.duckdb")),
        dataset_name="mockup",
    )


def table_rows(pipeline: dlt.Pipeline, table: str) -> list[dict[str, Any]]:
    """All rows of a loaded table; empty when dlt never created it (e.g. no child records)."""
    if table not in pipeline.default_schema.tables:
        return []
    with pipeline.sql_client() as client:
        with client.execute_query(f"SELECT * FROM {client.make_qualified_table_name(table)}") as cursor:
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]


def loaded_row_counts(pipeline: dlt.Pipeline) -> dict[str, int]:
    """Rows per table in the most recent run."""
    return dict(pipeline.last_trace.last_normalize_info.row_counts)


def assert_rows_match(expected: list[dict[str, Any]], rows: list[dict[str, Any]], key: str) -> None:
    """Every expected record was loaded once with equal scalar fields.

    Nested lists and objects are skipped here; check them through their child tables or
    flattened columns (`<field>__<subfield>`) in the test itself.
    """
    assert len(rows) == len(expected), f"expected {len(expected)} rows, loaded {len(rows)}"
    loaded = {str(row[_naming.normalize_identifier(key)]): row for row in rows}
    for record in expected:
        row = loaded.get(str(record[key]))
        assert row is not None, f"record {record[key]!r} was not loaded"
        for field, value in record.items():
            if value is None or isinstance(value, (list, dict)):
                continue
            column = _naming.normalize_identifier(field)
            assert column in row, f"record {record[key]!r}: column {column!r} missing"
            assert _normalize(row[column]) == _normalize(value), (
                f"record {record[key]!r} field {field!r}: expected {value!r}, loaded {row[column]!r}"
            )


def _normalize(value: Any) -> Any:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            return value
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return value
