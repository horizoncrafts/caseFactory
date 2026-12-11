"""Layer 3: extraction with dlt's generic `rest_api` source over real HTTP.

Real mockups add a second dlt client next to this one: the dlt verified source for the
service, vendored under tests/dlt_sources/ with its base URL pointed at the mockup, or a
custom dlt source when redirecting the verified source is too fragile.
"""

import httpx
import pytest
from dlt.sources.rest_api import rest_api_source

from tests.conftest import AUTH_HEADERS, TEST_TOKEN
from tests.dlt_rest_api_config import rest_api_config
from tests.support.dlt_helpers import assert_rows_match, loaded_row_counts, make_pipeline, table_rows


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


def test_incremental_load_picks_up_only_changed_records(live_server, dataset, tmp_path):
    if not dataset["items"]:
        pytest.skip("no items")
    config = rest_api_config(live_server, TEST_TOKEN)
    pipeline = make_pipeline("example_rest_api_incremental", tmp_path)

    pipeline.run(rest_api_source(config))
    assert loaded_row_counts(pipeline)["items"] == len(dataset["items"])

    target = dataset["items"][0]["id"]
    httpx.patch(
        f"{live_server}/v1/items/{target}", json={"name": "Renamed"}, headers=AUTH_HEADERS
    ).raise_for_status()

    pipeline.run(rest_api_source(config))
    assert loaded_row_counts(pipeline).get("items") == 1
    renamed = [row for row in table_rows(pipeline, "items") if row["id"] == target]
    assert [row["name"] for row in renamed] == ["Renamed"]
    assert len(table_rows(pipeline, "items")) == len(dataset["items"])
