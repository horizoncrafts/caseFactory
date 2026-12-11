"""Layer 2: API contract. Replace with the mocked service's endpoints, shapes, and errors."""

import math

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.paging import DEFAULT_LIMIT
from app.timestamps import parse_timestamp as parse

ENTITIES = ["categories", "items"]


def collect_pages(client: TestClient, path: str, limit: int, **params) -> list[list[dict]]:
    pages, after = [], None
    while True:
        query = {"limit": limit, **params} | ({"after": after} if after else {})
        response = client.get(path, params=query)
        assert response.status_code == 200, response.text
        body = response.json()
        pages.append(body["results"])
        after = body.get("paging", {}).get("next", {}).get("after")
        if after is None:
            return pages


def assert_error(response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


# Auth


def test_missing_token_is_rejected(app):
    assert_error(TestClient(app).get("/v1/items"), 401, "UNAUTHORIZED")


def test_wrong_token_is_rejected(app):
    response = TestClient(app).get("/v1/items", headers={"Authorization": "Bearer nope"})
    assert_error(response, 401, "UNAUTHORIZED")


def test_any_token_accepted_when_none_configured(data_dir, monkeypatch):
    monkeypatch.delenv("MOCKUP_TOKEN", raising=False)
    client = TestClient(create_app(data_dir=data_dir))
    assert client.get("/v1/items", headers={"Authorization": "Bearer anything"}).status_code == 200


# Listing and paging


@pytest.mark.parametrize("entity", ENTITIES)
def test_paging_returns_every_record_once_in_order(client, dataset, entity):
    limit = 7
    pages = collect_pages(client, f"/v1/{entity}", limit)
    assert len(pages) == max(1, math.ceil(len(dataset[entity]) / limit))
    assert all(len(page) <= limit for page in pages)
    assert [r["id"] for page in pages for r in page] == [r["id"] for r in dataset[entity]]


@pytest.mark.parametrize("entity", ENTITIES)
def test_default_page_size(client, dataset, entity):
    body = client.get(f"/v1/{entity}").json()
    assert len(body["results"]) == min(DEFAULT_LIMIT, len(dataset[entity]))


@pytest.mark.parametrize("limit", [0, 101])
def test_limit_out_of_range_is_rejected(client, limit):
    assert_error(client.get("/v1/items", params={"limit": limit}), 400, "VALIDATION_ERROR")


def test_invalid_cursor_is_rejected(client):
    assert_error(client.get("/v1/items", params={"after": "bogus"}), 400, "INVALID_CURSOR")


def test_updated_since_is_inclusive(client, dataset):
    if not dataset["items"]:
        pytest.skip("no items")
    timestamps = sorted(r["updated_at"] for r in dataset["items"])
    since = timestamps[len(timestamps) // 2]
    expected = [r["id"] for r in dataset["items"] if parse(r["updated_at"]) >= parse(since)]
    pages = collect_pages(client, "/v1/items", 100, updated_since=since)
    assert [r["id"] for page in pages for r in page] == expected


def test_invalid_updated_since_is_rejected(client):
    assert_error(client.get("/v1/items", params={"updated_since": "yesterday"}), 400, "VALIDATION_ERROR")


# Single records


@pytest.mark.parametrize("entity", ENTITIES)
def test_get_by_id_returns_the_record(client, dataset, entity):
    if not dataset[entity]:
        pytest.skip(f"no {entity}")
    record = dataset[entity][-1]
    response = client.get(f"/v1/{entity}/{record['id']}")
    assert response.status_code == 200
    assert response.json() == record


@pytest.mark.parametrize("entity", ENTITIES)
def test_get_missing_record_is_404(client, entity):
    assert_error(client.get(f"/v1/{entity}/does-not-exist"), 404, "NOT_FOUND")


def test_unknown_route_uses_error_shape(client):
    assert_error(client.get("/v1/nothing-here"), 404, "NOT_FOUND")


# Writes


def test_patch_updates_fields_and_bumps_updated_at(client, dataset):
    if not dataset["items"]:
        pytest.skip("no items")
    record = dataset["items"][0]
    response = client.patch(f"/v1/items/{record['id']}", json={"name": "Renamed"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["name"] == "Renamed"
    assert parse(updated["updated_at"]) > max(parse(r["updated_at"]) for r in dataset["items"])
    assert client.get(f"/v1/items/{record['id']}").json() == updated


def test_patch_rejects_unknown_fields(client, dataset):
    if not dataset["items"]:
        pytest.skip("no items")
    response = client.patch(f"/v1/items/{dataset['items'][0]['id']}", json={"colour": "red"})
    assert_error(response, 400, "VALIDATION_ERROR")


def test_patch_missing_record_is_404(client):
    assert_error(client.patch("/v1/items/does-not-exist", json={"name": "x"}), 404, "NOT_FOUND")


# Discovery


def test_mockup_info(app, manifest, dataset):
    body = TestClient(app).get("/__mockup/info").json()
    assert body["name"] == manifest["name"]
    assert body["api_versions"] == manifest["api_versions"]
    assert body["default_api_version"] == manifest["default_api_version"]
    assert body["version"]
    assert body["entities"] == {entity: len(records) for entity, records in dataset.items()}


def test_mockup_health(app):
    response = TestClient(app).get("/__mockup/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
