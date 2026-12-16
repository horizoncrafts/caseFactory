"""Generic dlt REST config; replace only the base URL and token for a running case."""
from app.mockup import load_manifest
from dlt.sources.rest_api import RESTAPIConfig


def rest_api_config(base_url: str, token: str) -> RESTAPIConfig:
    manifest = load_manifest()
    paginator = (
        {"type": "cursor", "cursor_path": "paging.next.after", "cursor_param": "after"}
        if manifest["name"] == "hubspot" else
        {"type": "cursor", "cursor_path": "data[-1].id", "cursor_param": "starting_after",
         "has_more_path": "has_more", "stop_after_empty_page": True}
    )
    return {
        "client": {"base_url": base_url, "auth": {"type": "bearer", "token": token}, "paginator": paginator},
        "resource_defaults": {"primary_key": "id", "write_disposition": "merge"},
        "resources": [
            {"name": name, "endpoint": {"path": spec["list_path"],
                                       "data_selector": manifest["list_key"], "params": {"limit": 5}}}
            for name, spec in manifest["entities"].items()
        ],
    }
