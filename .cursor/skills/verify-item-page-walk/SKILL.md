---
name: verify-item-page-walk
description: "Prove the Example mockup returns each item page walk intact. Use when a change touches list_items, paginate, page_response, or parse_timestamp in library/_template, or when an item sync drops or repeats rows."
---

# Item page walk

**Property.** A client that asks `GET /v1/items` and then follows `paging.next.after` receives each item whose `updated_at` is at or after `updated_since` exactly once, in store order. Omitting `updated_since` means every item. A cursor `str(i)` resumes at that index in the filtered list, and `"0"` resumes at the start.

**Harm.** The page is short, or the next cursor skips ahead, and a sync drops or repeats an item. The mockup tests still pass: they walk one fixture, at limit 7 with no filter and at limit 100 with one `updated_since`.

## When this applies

Run the check when the diff touches any of these. The sync commit is `22636b5c6ffb0da3a4611b95196ecd08d8bddb8a`. If the covered lines have changed since that commit, the check is out of date until someone confirms it still describes them.

| File | What the check calls |
|---|---|
| `library/_template/app/routers/v1/items.py` | `list_items` |
| `library/_template/app/paging.py` | `paginate`, `page_response` |
| `library/_template/app/timestamps.py` | `parse_timestamp`, because `list_items` uses it to compare `updated_at` |
| `library/_template/app/store.py` | `Store.all`, for item order only |

`list_categories` calls the same `paginate`, but this check never calls it. A change that is only in `library/_template/app/routers/v1/categories.py` is outside this check.

## Run

From the repo root, with the project venv:

```bash
.venv/bin/python .cursor/skills/verify-item-page-walk/check.py
```

`PASS` means every walk in the bound held. The run takes a few seconds and needs no extra install. `FAIL` prints one counterexample and exits 1.

## Read a failure

The counterexample is a store, one `updated_since`, one `limit`, a start cursor, then the `GET /v1/items` calls a client would make.

The bug is in `list_items`, `paginate`, or `page_response` when those calls really drop, repeat, or reorder an id relative to store order and the inclusive bound. Fix the product code, or report the counterexample if the behavior is intentional and the user has not asked for a change.

The checker is wrong when a person can follow those same calls and the returned ids are already the right ones, but they differ from the `expected` line. `expected` is computed by `instant()` and `expected()` in `check.py`, not by copying `list_items`. `instant()` treats a trailing `Z` and a naive timestamp as UTC and keeps a numeric offset. That is the specification. Do not edit product code to match a wrong `expected` line. Edit `check.py`, then re-run.

A `FAIL` that is a real dropped item is a bug even if pytest is green.

## Bounds

The check builds every item list of length 0 through 6. Each item's `updated_at` is one of:

- `2026-01-01T00:00:00Z`
- `2026-06-01T00:00:00Z`
- `2026-06-01T00:00:00` (naive, specified as UTC)
- `2026-06-01T02:00:00+02:00` (the same instant as the June UTC forms)

`limit` is 1 through 6, and 100 (`MAX_LIMIT`). `updated_since` is omitted, `2025-01-01T00:00:00Z`, each stamp above, or `2027-01-01T00:00:00Z`. For each of those, it walks from no cursor, from `"0"`, and from `str(i)` for every index in the filtered list.

One step in the checker is one call to `list_items`, which is one request: filter, then `paginate`, then `page_response`.

## Left out

- A `PATCH` while a client is still paging. `update` can move an older item into the `updated_since` window and shift later offsets. This check uses a store that does not change between pages.
- Lists longer than 6, and limits other than 1 through 6 and 100.
- Cursors other than omitted, `"0"`, and `str(i)` for an index in the filtered list. `paginate` treats any `str.isdigit()` cursor as an index. `"²".isdigit()` is true, and `int("²")` then raises `ValueError` instead of `MockupError` `INVALID_CURSOR`. That path is not in this check.
- Auth, schema validation, reference checks, category listing, and dlt.

A pass covers this bound, not every list the service can hold.

## Update the verification

When a change is meant to keep this property, re-run the check. Move the sync commit in this file forward only after you have read the diff of the covered files and confirmed the checker still describes that code. A green run is not that confirmation.

When a change is meant to alter the walk, the inclusive bound, or which timestamp forms count as UTC, update `check.py` in the same change so `expected()` states the new rule, re-run, and only then move the sync commit.

Do not weaken the bound or the property to make a failure go away.
