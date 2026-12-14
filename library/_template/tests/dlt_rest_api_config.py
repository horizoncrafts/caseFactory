"""dlt `rest_api` source config for this mockup. Doubles as a copy-paste example for case users."""

from dlt.sources.rest_api import RESTAPIConfig

PAGE_SIZE = 10


def rest_api_config(base_url: str, token: str, initial_value: str = "1970-01-01T00:00:00Z") -> RESTAPIConfig:
    return {
        "client": {
            "base_url": f"{base_url}/v1/",
            "auth": {"type": "bearer", "token": token},
            "paginator": {"type": "cursor", "cursor_path": "paging.next.after", "cursor_param": "after"},
        },
        "resource_defaults": {
            "primary_key": "id",
            "write_disposition": "merge",
        },
        "resources": [
            {
                "name": "categories",
                "endpoint": {"path": "categories", "data_selector": "results", "params": {"limit": PAGE_SIZE}},
            },
            {
                "name": "items",
                "endpoint": {
                    "path": "items",
                    "data_selector": "results",
                    "params": {
                        "limit": PAGE_SIZE,
                        "updated_since": {
                            "type": "incremental",
                            "cursor_path": "updated_at",
                            "initial_value": initial_value,
                        },
                    },
                },
            },
        ],
    }
