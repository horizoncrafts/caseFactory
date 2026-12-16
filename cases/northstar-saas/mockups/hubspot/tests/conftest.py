"""Shared fixtures. Expected values must come from `dataset`, never from hardcoded numbers,
so the suite also runs against a case's data (MOCKUP_DATA_DIR)."""

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import Client

from app.main import create_app
from app.mockup import MOCKUP_ROOT, load_manifest
from tests.support.live_server import serve

os.environ.setdefault("RUNTIME__DLTHUB_TELEMETRY", "false")

TEST_TOKEN = "test-token"
AUTH_HEADERS = {"Authorization": f"Bearer {TEST_TOKEN}"}


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return Path(os.environ.get("MOCKUP_DATA_DIR") or MOCKUP_ROOT / "templates")


@pytest.fixture(scope="session")
def manifest() -> dict[str, Any]:
    return load_manifest()


@pytest.fixture(scope="session")
def dataset(data_dir: Path, manifest: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Raw records per entity as stored in the data files."""
    records = {}
    for entity in manifest["entities"]:
        path = data_dir / f"{entity}.json"
        records[entity] = json.loads(path.read_text()) if path.exists() else []
    return records


@pytest.fixture
def app(data_dir: Path) -> FastAPI:
    return create_app(data_dir=data_dir, token=TEST_TOKEN)


@pytest.fixture
def client(live_server: str) -> Iterator[Client]:
    with Client(base_url=live_server, headers=AUTH_HEADERS, trust_env=False) as client:
        yield client


@pytest.fixture
def live_server(app: FastAPI) -> Iterator[str]:
    """Base URL of the app served over real HTTP, for clients such as dlt."""
    with serve(app) as base_url:
        yield base_url
