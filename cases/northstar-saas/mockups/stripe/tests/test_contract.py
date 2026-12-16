"""Contract checks use data-derived expectations, including when copied into cases."""
import pytest

from tests.conftest import AUTH_HEADERS


@pytest.mark.parametrize("authorized, expected", [(None, 401), ("Bearer", 401),
                                                   ("Bearer wrong", 401), (AUTH_HEADERS["Authorization"], 200)])
def test_bearer_handling(live_server, manifest, authorized, expected):
    from httpx import Client
    path = next(iter(manifest["entities"].values()))["list_path"]
    with Client(base_url=live_server, trust_env=False) as client:
        response = client.get(path, headers={} if authorized is None else {"Authorization": authorized})
    assert response.status_code == expected
    if expected == 401:
        body = response.json()
        assert "message" in (body if manifest["name"] == "hubspot" else body["error"])


def test_discovery(live_server, manifest, dataset):
    from httpx import Client
    from app.mockup import load_version
    with Client(base_url=live_server, trust_env=False) as client:
        assert client.get("/__mockup/health").json() == {"status": "ok"}
        result = client.get("/__mockup/info").json()
    assert result == {
        "name": manifest["name"], "version": load_version(), "service": manifest["service"],
        "default_api_version": manifest["default_api_version"], "api_versions": manifest["api_versions"],
        "entities": {name: len(rows) for name, rows in dataset.items()},
    }


def test_resources(client, manifest, dataset):
    hubspot = manifest["name"] == "hubspot"
    key = manifest["list_key"]
    for entity, spec in manifest["entities"].items():
        path = spec["list_path"]
        params = dict(limit=3)
        visible = [row for row in dataset[entity] if not row.get("archived")]
        expected = sorted(visible, key=lambda row: int(row["id"])) if hubspot else sorted(
            visible, key=lambda row: (row["created"], row["id"]), reverse=True)
        loaded = []
        while True:
            response = client.get(path, params=params)
            assert response.status_code == 200
            body = response.json()
            assert len(body[key]) <= 3
            loaded.extend(body[key])
            assert len(loaded) <= len(expected)
            if hubspot:
                if "paging" not in body:
                    break
                assert body[key]
                params["after"] = body["paging"]["next"]["after"]
                assert params["after"] == body[key][-1]["id"]
            else:
                assert body["object"] == "list" and body["url"] == path
                if not body["has_more"]:
                    break
                assert body[key]
                params["starting_after"] = body[key][-1]["id"]
        assert loaded == expected
        for row in dataset[entity]:
            params = {"archived": row["archived"]} if hubspot else {}
            assert client.get(f"{path}/{row['id']}", params=params).json() == row
        assert client.get(f"{path}/does-not-exist").status_code == 404
        assert client.post(path, json={}).status_code == 405
        assert client.get(path, params={"limit": 101}).status_code == 400
        cursor = "after" if hubspot else "starting_after"
        assert client.get(path, params={cursor: "invalid"}).status_code == 400
        if hubspot:
            archived = client.get(path, params={"archived": "true", "limit": 100}).json()[key]
            assert archived == sorted((r for r in dataset[entity] if r["archived"]),
                                      key=lambda row: int(row["id"]))[:100]
            if visible:
                field = next(iter(visible[0]["properties"]))
                subset = client.get(path, params={"properties": field}).json()[key]
                assert subset[0]["properties"] == {field: expected[0]["properties"][field]}
        elif expected:
            last = expected[-1]
            reverse = client.get(path, params={"ending_before": last["id"], "limit": 2}).json()
            assert reverse[key] == expected[:-1][-2:]
            assert reverse["has_more"] == (len(expected) - 1 > 2)
            query = {"created[gte]": expected[0]["created"]}
            if entity == "customers":
                query["email"] = expected[0]["email"]
                filtered = [r for r in expected if r["email"] == query["email"]]
            else:
                query.update(customer=expected[0]["customer"], status=expected[0]["status"])
                filtered = [r for r in expected if r["customer"] == query["customer"]
                            and r["status"] == query["status"]]
            assert client.get(path, params=query).json()[key] == [
                r for r in filtered if r["created"] >= query["created[gte]"]][:10]
