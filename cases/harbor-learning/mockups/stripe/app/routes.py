"""Read-only Stripe customer and invoice endpoints; UTC seconds and minor units."""
from fastapi import APIRouter, Depends, Query, Request

from app.deps import get_store, require_token
from app.errors import MockupError

router = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])
ENTITIES = {"customers", "invoices"}


def check_entity(entity):
    if entity not in ENTITIES:
        raise MockupError(404, "resource_missing", f"Unsupported resource: {entity}")


@router.get("/{entity}")
def list_objects(request: Request, entity: str, limit: int = Query(10, ge=1, le=100),
                 starting_after: str | None = None, ending_before: str | None = None,
                 created_gte: int | None = Query(None, alias="created[gte]", ge=0),
                 created_lt: int | None = Query(None, alias="created[lt]", ge=0),
                 customer: str | None = None, email: str | None = None, status: str | None = None):
    check_entity(entity)
    if starting_after is not None and ending_before is not None:
        raise MockupError(400, "parameter_invalid", "Use only one pagination cursor")
    if (entity == "customers" and (customer is not None or status is not None)
            or entity == "invoices" and email is not None):
        raise MockupError(400, "parameter_unknown", "Filter not supported on this resource")
    if status is not None and status not in {"paid", "open", "void", "draft", "uncollectible"}:
        raise MockupError(400, "parameter_invalid", "Invalid invoice status")
    rows = sorted((row for row in get_store(request).all(entity)
                   if (created_gte is None or row["created"] >= created_gte)
                   and (created_lt is None or row["created"] < created_lt)
                   and (customer is None or row.get("customer") == customer)
                   and (email is None or row.get("email") == email)
                   and (status is None or row.get("status") == status)),
                  key=lambda row: (row["created"], row["id"]), reverse=True)
    cursor = starting_after if starting_after is not None else ending_before
    if cursor is not None:
        positions = {row["id"]: index for index, row in enumerate(rows)}
        if cursor not in positions:
            raise MockupError(400, "resource_missing", f"Unknown cursor {cursor}")
        index = positions[cursor]
        rows = rows[index + 1:] if starting_after is not None else rows[:index]
    page = rows[-limit:] if ending_before is not None else rows[:limit]
    return {"object": "list", "url": f"/v1/{entity}", "has_more": len(rows) > limit, "data": page}


@router.get("/{entity}/{record_id}")
def get_object(request: Request, entity: str, record_id: str):
    check_entity(entity)
    row = get_store(request).get(entity, record_id)
    if row is None:
        raise MockupError(404, "resource_missing", f"No such {entity} record: {record_id}")
    return row
