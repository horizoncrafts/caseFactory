"""App factory. Run with `uvicorn --factory app.main:create_app`."""

import os
from pathlib import Path

from fastapi import FastAPI

from app import meta
from app.errors import install_error_handlers
from app.mockup import SCHEMA_DIR, data_dir_from_env, load_manifest, load_version
from app.routers import v1
from app.store import Store


def create_app(data_dir: Path | None = None, token: str | None = None) -> FastAPI:
    """`token` defaults to MOCKUP_TOKEN; when neither is set, any bearer token is accepted."""
    manifest = load_manifest()
    version = load_version()
    store = Store.load(manifest, data_dir or data_dir_from_env(), SCHEMA_DIR)

    app = FastAPI(title=f"{manifest['service']} mockup", version=version)
    app.state.manifest = manifest
    app.state.version = version
    app.state.store = store
    app.state.token = token if token is not None else os.environ.get("MOCKUP_TOKEN") or None

    install_error_handlers(app)
    app.include_router(meta.router)
    app.include_router(v1.router)
    return app
