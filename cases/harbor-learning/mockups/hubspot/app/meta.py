"""Endpoints every mockup exposes for discovery (used by case-mcp). No auth."""

from fastapi import APIRouter, Request

router = APIRouter(prefix="/__mockup", tags=["mockup"])


@router.get("/info")
def info(request: Request) -> dict:
    manifest = request.app.state.manifest
    store = request.app.state.store
    return {
        "name": manifest["name"],
        "service": manifest["service"],
        "version": request.app.state.version,
        "api_versions": manifest["api_versions"],
        "default_api_version": manifest["default_api_version"],
        "entities": {name: store.count(name) for name in store.entity_names},
    }


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}
