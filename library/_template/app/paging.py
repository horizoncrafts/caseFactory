"""Cursor paging. Adapt to the mocked service's paging style (cursor, offset, page token, ...)."""

from typing import Any

from app.errors import MockupError

DEFAULT_LIMIT = 10
MAX_LIMIT = 100


def paginate(records: list[Any], limit: int, after: str | None) -> tuple[list[Any], str | None]:
    start = 0
    if after is not None:
        if not after.isdigit():
            raise MockupError(400, "INVALID_CURSOR", f"Invalid paging cursor {after!r}")
        start = int(after)
    end = start + limit
    return records[start:end], (str(end) if end < len(records) else None)


def page_response(page: list[Any], next_after: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"results": page}
    if next_after is not None:
        body["paging"] = {"next": {"after": next_after}}
    return body
