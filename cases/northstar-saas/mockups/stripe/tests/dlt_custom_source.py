"""Custom dlt source with an injectable base URL and native paging for this API subset.

The upstream verified connectors target a broader live API (HubSpot search, Stripe
additional objects); this deliberately uses only the explicitly implemented subset.
"""
import dlt
import httpx

from app.mockup import load_manifest


@dlt.source
def mockup_source(base_url, token, initial_values=None):
    manifest = load_manifest()
    hubspot = manifest["name"] == "hubspot"
    cursor_field = "updatedAt" if hubspot else "created"
    initial_values = initial_values or {}

    def fetch(path, incremental):
        query = {"limit": 4}
        if not hubspot and incremental.last_value is not None:
            query["created[gte]"] = incremental.last_value
        with httpx.Client(base_url=base_url, timeout=5, trust_env=False,
                          headers={"Authorization": f"Bearer {token}"}) as client:
            while True:
                result = client.get(path, params=query)
                result.raise_for_status()
                page = result.json()
                yield page[manifest["list_key"]]
                if hubspot and "paging" in page:
                    query["after"] = page["paging"]["next"]["after"]
                elif not hubspot and page["has_more"]:
                    query["starting_after"] = page["data"][-1]["id"]
                else:
                    break

    def resource(name, path):
        # HubSpot's list endpoint does not have a modified-since filter. dlt manages the
        # watermark locally. Stripe applies its inclusive created filter server-side.
        @dlt.resource(name=name, primary_key="id", write_disposition="merge")
        def extract(cursor=dlt.sources.incremental(cursor_field, initial_value=initial_values.get(name))):
            yield from fetch(path, cursor)
        return extract

    return [resource(name, spec["list_path"]) for name, spec in manifest["entities"].items()]
