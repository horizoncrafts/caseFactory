#!/usr/bin/env python3
"""Every item page walk up to a bound, against the real list_items code.

From the repo root:

    .venv/bin/python .cursor/skills/verify-item-page-walk/check.py

Exit 0 prints PASS. Exit 1 prints the first walk that dropped, repeated, or
reordered an item, as the pages a client would see.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "library" / "_template"))

from app.errors import MockupError  # noqa: E402
from app.paging import MAX_LIMIT  # noqa: E402
from app.routers.v1.items import list_items  # noqa: E402
from app.store import Store  # noqa: E402

# Lists longer than this, and page sizes other than 1..BOUND and MAX_LIMIT, are not checked.
BOUND = 6

# Instants the checker understands on its own. Naive means UTC, which is the
# promise in parse_timestamp. The June forms are one instant written three ways.
STAMPS = (
    "2026-01-01T00:00:00Z",
    "2026-06-01T00:00:00Z",
    "2026-06-01T00:00:00",
    "2026-06-01T02:00:00+02:00",
)
SINCE_VALUES = (None, "2025-01-01T00:00:00Z", *STAMPS, "2027-01-01T00:00:00Z")
LIMITS = (*range(1, BOUND + 1), MAX_LIMIT)


def instant(value: str) -> datetime:
    """Absolute instant of a stamp this checker generates."""
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def expected(records: list[dict], since: str | None) -> list[dict]:
    if since is None:
        return list(records)
    cutoff = instant(since)
    return [record for record in records if instant(record["updated_at"]) >= cutoff]


def records_of(length: int, stamps: tuple[str, ...]) -> list[dict]:
    return [
        {"id": f"item-{index}", "updated_at": stamp}
        for index, stamp in enumerate(stamps)
    ]


def store_of(records: list[dict]) -> Store:
    return Store({"items": {record["id"]: record for record in records}})


def one_page(store: Store, limit: int, after: str | None, since: str | None) -> tuple[list[str], str | None]:
    body = list_items(store, limit, after, since)
    nxt = (body.get("paging") or {}).get("next", {}).get("after")
    return [record["id"] for record in body["results"]], nxt


def walk(store: Store, limit: int, since: str | None, after: str | None) -> list[tuple[str | None, list[str], str | None]]:
    pages = []
    seen = []
    for _ in range(BOUND + 3):
        ids, nxt = one_page(store, limit, after, since)
        pages.append((after, ids, nxt))
        if nxt is None:
            return pages
        if nxt in seen:
            pages.append(("CYCLE", [], nxt))
            return pages
        seen.append(nxt)
        after = nxt
    pages.append(("UNENDED", [], after))
    return pages


def flatten(pages: list[tuple[str | None, list[str], str | None]]) -> list[str]:
    return [item_id for _, ids, _ in pages for item_id in ids]


def describe(records: list[dict], since: str | None, limit: int, start: str | None, pages, wanted: list[str]) -> str:
    order = ", ".join(f"{record['id']} @ {record['updated_at']}" for record in records) or "(empty)"
    steps = [f"store order: {order}", f"updated_since: {since!r}", f"limit: {limit}", f"start cursor: {start!r}"]
    for after, ids, nxt in pages:
        steps.append(f"GET /v1/items after={after!r} -> {ids} next={nxt!r}")
    steps.append(f"walk returned {flatten(pages)}")
    steps.append(f"expected      {wanted}")
    return "\n".join(steps)


def fail(message: str) -> None:
    print("FAIL")
    print(message)
    raise SystemExit(1)


def check() -> int:
    checked = 0
    for length in range(BOUND + 1):
        for stamps in product(STAMPS, repeat=length):
            records = records_of(length, stamps)
            store = store_of(records)
            for since in SINCE_VALUES:
                wanted = [record["id"] for record in expected(records, since)]
                for limit in LIMITS:
                    for start_at in range(len(wanted) + 1):
                        # "0" is the same index as a missing cursor. A client can send either.
                        cursors = (None, "0") if start_at == 0 else (str(start_at),)
                        for start in cursors:
                            try:
                                pages = walk(store, limit, since, start)
                            except MockupError as exc:
                                fail(
                                    describe(records, since, limit, start, [], wanted[start_at:])
                                    + f"\nlist_items raised {exc.status} {exc.code}: {exc}"
                                )
                            got = flatten(pages)
                            suffix = wanted[start_at:]
                            checked += 1
                            if got != suffix or any(after in ("CYCLE", "UNENDED") for after, _, _ in pages):
                                fail(describe(records, since, limit, start, pages, suffix))
                            widths = [len(ids) for _, ids, _ in pages]
                            if suffix and widths:
                                if any(width == 0 for width in widths[:-1]) or any(width > limit for width in widths):
                                    fail(
                                        describe(records, since, limit, start, pages, suffix)
                                        + "\na page was empty or longer than limit"
                                    )
                                if any(width != limit for width in widths[:-1]):
                                    fail(
                                        describe(records, since, limit, start, pages, suffix)
                                        + "\na page before the last was short"
                                    )
    return checked


if __name__ == "__main__":
    count = check()
    print("PASS")
    print(f"checked {count} page walks")
    print(f"bound: item lists of length 0..{BOUND}, limits 1..{BOUND} and {MAX_LIMIT}")
    print("updated_since: omitted, before every stamp, after every stamp, or equal to a stamp")
