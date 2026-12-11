from fastapi import APIRouter, Depends, Query

from app.deps import get_store
from app.errors import MockupError
from app.paging import DEFAULT_LIMIT, MAX_LIMIT, page_response, paginate
from app.store import Store

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
def list_categories(
    store: Store = Depends(get_store),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    after: str | None = None,
) -> dict:
    page, next_after = paginate(store.all("categories"), limit, after)
    return page_response(page, next_after)


@router.get("/{category_id}")
def get_category(category_id: str, store: Store = Depends(get_store)) -> dict:
    category = store.get("categories", category_id)
    if category is None:
        raise MockupError(404, "NOT_FOUND", f"Category {category_id!r} not found")
    return category
