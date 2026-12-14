from fastapi import APIRouter, Depends, Query

from app.deps import get_store
from app.errors import MockupError
from app.paging import DEFAULT_LIMIT, MAX_LIMIT, page_response, paginate
from app.store import Store
from app.timestamps import parse_timestamp

router = APIRouter(prefix="/items", tags=["items"])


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
    item = store.get("items", item_id)
    if item is None:
        raise MockupError(404, "NOT_FOUND", f"Item {item_id!r} not found")
    return item
