from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from app.deps import get_store
from app.errors import MockupError
from app.paging import DEFAULT_LIMIT, MAX_LIMIT, page_response, paginate
from app.store import Store
from app.timestamps import now_timestamp, parse_timestamp

router = APIRouter(prefix="/items", tags=["items"])


class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    price: float | None = Field(default=None, ge=0)
    tags: list[str] | None = None


@router.get("")
def list_items(
    store: Store = Depends(get_store),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    after: str | None = None,
    updated_since: str | None = Query(None, description="Inclusive lower bound on updated_at"),
) -> dict:
    records = store.all("items")
    if updated_since is not None:
        since = parse_timestamp(updated_since)
        records = [r for r in records if parse_timestamp(r["updated_at"]) >= since]
    page, next_after = paginate(records, limit, after)
    return page_response(page, next_after)


@router.get("/{item_id}")
def get_item(item_id: str, store: Store = Depends(get_store)) -> dict:
    return _get_or_404(store, item_id)


@router.patch("/{item_id}")
def update_item(item_id: str, update: ItemUpdate, store: Store = Depends(get_store)) -> dict:
    _get_or_404(store, item_id)
    changes = update.model_dump(exclude_unset=True)
    changes["updated_at"] = now_timestamp()
    return store.update("items", item_id, changes)


def _get_or_404(store: Store, item_id: str) -> dict:
    item = store.get("items", item_id)
    if item is None:
        raise MockupError(404, "NOT_FOUND", f"Item {item_id!r} not found")
    return item
