"""Layer 3: extraction with dlt's generic `rest_api` source over real HTTP.

Real mockups add a second dlt client next to this one: the dlt verified source for the
service, vendored under tests/dlt_sources/ with its base URL pointed at the mockup, or a
custom dlt source when redirecting the verified source is too fragile.
"""

from datetime import datetime

import pytest
from dlt.sources.rest_api import rest_api_source

from tests.conftest import TEST_TOKEN
from tests.dlt_rest_api_config import rest_api_config
from tests.support.dlt_helpers import assert_rows_match, make_pipeline, table_rows
from tests.support.live_server import serve


def test_full_load_matches_data_files(live_server, dataset, tmp_path):
    pipeline = make_pipeline("example_rest_api", tmp_path)
    pipeline.run(rest_api_source(rest_api_config(live_server, TEST_TOKEN)))

    for entity in ("categories", "items"):
        assert_rows_match(dataset[entity], table_rows(pipeline, entity), key="id")

    expected_tags = sorted(
        (item["id"], tag) for item in dataset["items"] for tag in item.get("tags") or []
    )
    items_by_dlt_id = {row["_dlt_id"]: row["id"] for row in table_rows(pipeline, "items")}
    loaded_tags = sorted(
        (items_by_dlt_id[row["_dlt_parent_id"]], row["value"]) for row in table_rows(pipeline, "items__tags")
    )
    assert loaded_tags == expected_tags


def test_incremental_cursor_filters_by_updated_since(app, dataset, tmp_path):
    """dlt sends its cursor as `updated_since`, and only items updated since then load."""
    if not dataset["items"]:
        pytest.skip("no items")
    timestamps = sorted(r["updated_at"] for r in dataset["items"])
    since = timestamps[len(timestamps) // 2]
    sent: list[str | None] = []

    @app.middleware("http")
    async def record_updated_since(request, call_next):
        if request.url.path == "/v1/items":
            sent.append(request.query_params.get("updated_since"))
        return await call_next(request)

    pipeline = make_pipeline("example_rest_api_incremental", tmp_path)
    with serve(app) as base_url:
        pipeline.run(rest_api_source(rest_api_config(base_url, TEST_TOKEN, initial_value=since)))

    assert sent and all(v is not None and parse(v) == parse(since) for v in sent), sent
    expected = {r["id"] for r in dataset["items"] if parse(r["updated_at"]) >= parse(since)}
    assert {row["id"] for row in table_rows(pipeline, "items")} == expected


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value)
