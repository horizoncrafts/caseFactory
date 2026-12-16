"""Compare both dlt extraction paths with source files in DuckDB."""
import pytest
from dlt.sources.rest_api import rest_api_source

from tests.conftest import TEST_TOKEN
from tests.dlt_rest_api_config import rest_api_config
from tests.dlt_custom_source import mockup_source
from tests.support.dlt_helpers import assert_rows_match, make_pipeline, table_rows


def expected_rows(table, manifest, dataset):
    return [r for r in dataset[table] if not r.get("archived")]


def compare_rows(expected, actual):
    assert_rows_match(expected, actual, key="id")
    by_id = {row["id"]: row for row in actual}
    for record in expected:
        for parent in ("metadata", "properties"):
            for key, value in record.get(parent, {}).items():
                assert by_id[record["id"]][f"{parent}__{key}"] == value


@pytest.mark.parametrize("source_type", ["generic", "custom"])
def test_full_load_matches_data_files(source_type, live_server, manifest, dataset, tmp_path):
    pipeline = make_pipeline(f"{manifest['name']}_{source_type}", tmp_path)
    source = (rest_api_source(rest_api_config(live_server, TEST_TOKEN)) if source_type == "generic"
              else mockup_source(live_server, TEST_TOKEN))
    pipeline.run(source)
    for table in manifest["entities"]:
        compare_rows(expected_rows(table, manifest, dataset), table_rows(pipeline, table))


def test_custom_incremental_only_loads_eligible_rows(live_server, manifest, dataset, tmp_path):
    cursor = "updatedAt" if manifest["name"] == "hubspot" else "created"
    initial = {}
    for table in manifest["entities"]:
        timestamps = sorted(row[cursor] for row in expected_rows(table, manifest, dataset))
        if timestamps:
            initial[table] = timestamps[len(timestamps) // 2]
    pipeline = make_pipeline(f"{manifest['name']}_incremental", tmp_path)
    pipeline.run(mockup_source(live_server, TEST_TOKEN, initial))
    for table in manifest["entities"]:
        expected = [r for r in expected_rows(table, manifest, dataset) if r[cursor] >= initial[table]]
        compare_rows(expected, table_rows(pipeline, table))
    repeated = pipeline.run(mockup_source(live_server, TEST_TOKEN, initial))
    assert not repeated.loads_ids, "re-running with unchanged data should load no rows"


def test_incremental_loads_new_records_without_reloading_unchanged(live_server, manifest, dataset, tmp_path):
    import json
    from datetime import datetime, timedelta

    from app.main import create_app
    from tests.support.live_server import serve

    source = lambda url: mockup_source(url, TEST_TOKEN)
    pipeline = make_pipeline(f"{manifest['name']}_new_records", tmp_path)
    pipeline.run(source(live_server))
    data_dir = tmp_path / "next_snapshot"
    data_dir.mkdir()
    new_rows = {}
    for table, rows in dataset.items():
        new_rows[table] = list(rows)
        active = expected_rows(table, manifest, dataset)
        if active and manifest["name"] == "hubspot":
            latest = max(active, key=lambda row: row["updatedAt"])
            updated = datetime.fromisoformat(latest["updatedAt"]) + timedelta(days=1)
            new_rows[table].append(latest | {"id": str(max(int(r["id"]) for r in rows) + 1),
                                            "updatedAt": updated.isoformat().replace("+00:00", "Z")})
        elif active:
            latest = max(active, key=lambda row: row["created"])
            identifier = latest["id"] + "next"
            while any(row["id"] == identifier for row in rows):
                identifier += "x"
            new_rows[table].append(latest | {"id": identifier, "created": latest["created"] + 1})
        (data_dir / f"{table}.json").write_text(json.dumps(new_rows[table]))
    with serve(create_app(data_dir=data_dir, token=TEST_TOKEN)) as next_url:
        pipeline.run(source(next_url))
        for table in manifest["entities"]:
            compare_rows(expected_rows(table, manifest, new_rows), table_rows(pipeline, table))
        assert not pipeline.run(source(next_url)).loads_ids
