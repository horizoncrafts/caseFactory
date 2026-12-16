"""Read-only HubSpot CRM v3 contact and company object endpoints."""
from fastapi import APIRouter, Depends, Query, Request

from app.deps import get_store, require_token
from app.errors import MockupError

router = APIRouter(prefix="/crm/v3/objects", dependencies=[Depends(require_token)])
ENTITIES = {"contacts", "companies"}


def project(record, properties):
    if properties is None:
        return record
    return {**record, "properties": {
        key: record["properties"].get(key) for key in properties.split(",") if key
    }}


def check_entity(entity):
    if entity not in ENTITIES:
        raise MockupError(404, "OBJECT_NOT_FOUND", f"Unsupported object type: {entity}")


@router.get("/{entity}")
def list_objects(request: Request, entity: str, limit: int = Query(10, ge=1, le=100),
                 after: str | None = None, archived: bool = False, properties: str | None = None):
    check_entity(entity)
    if after is not None and (not after.isascii() or not after.isdecimal() or len(after) > 40):
        raise MockupError(400, "VALIDATION_ERROR", "after must be a CRM object ID")
    rows = sorted(
        (row for row in get_store(request).all(entity) if row["archived"] == archived
         and (after is None or int(row["id"]) > int(after))),
        key=lambda row: int(row["id"]),
    )
    result = {"results": [project(row, properties) for row in rows[:limit]]}
    if len(rows) > limit:
        cursor = rows[limit - 1]["id"]
        result["paging"] = {"next": {"after": cursor, "link": str(request.url.include_query_params(after=cursor))}}
    return result


@router.get("/{entity}/{record_id}")
def get_object(request: Request, entity: str, record_id: str, archived: bool = False,
               properties: str | None = None):
    check_entity(entity)
    record = get_store(request).get(entity, record_id)
    if record is None or record["archived"] != archived:
        raise MockupError(404, "OBJECT_NOT_FOUND", f"Record {record_id} not found")
    return project(record, properties)
