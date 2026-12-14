# Case Factory: agent guide

Read `README.md` first for the concepts: case, mockup, Mockup Library.

## Rules

- **When there are edits to a mockup code inside a case** (`cases/<case>/mockups/`, `cases/<case>/runtime/`) remember to add annotation in its VERSION file.
- **Mockups are self-contained.** No imports between mockups and no shared runtime package; a mockup
directory must work after being copied anywhere. Shared helpers come from `library/_template/`.
- **Every mockup change keeps its test suite green** and gets a `CHANGELOG.md` entry. Flag entries that
change `data_schema/` with **Data schema change** and describe how to migrate case data.
- **Tests derive expected values from the data files**, never hardcoded counts, so the same suite
validates a case's data via `MOCKUP_DATA_DIR`.
- Run each mockup's suite in its own pytest process, from the mockup directory.

## Mockup conventions

See `library/_template/` for a working example of each convention.

- `mockup.yaml`: name, service, API versions (default is the newest), suggested host port, and
entities with id fields and cross-entity references.
- `VERSION`: content hash of the mockup directory.
- Data: one `<entity>.json` file per entity, holding a JSON array, read from `/data` (`MOCKUP_DATA_DIR`).
It is validated against `data_schema/<entity>.schema.json` and the references at startup; invalid
data stops the mockup. Mockups are read-only. To change data, restart the mockup on a different data directory.
- `docs/SCHEMA.md` documents the source data; `templates/` holds a complete example dataset, sized
larger than one page of results.
- Behave like the real API: path-versioned routes, auth headers (any bearer token unless
`MOCKUP_TOKEN` is set), pagination style, and error shapes.
- Every mockup serves `/__mockup/info` and `/__mockup/health` without auth.
- The container listens on port 8000 and runs `uvicorn --factory app.main:create_app`.

## Mockup test suite (`tests/`)

1. Data schema: data files match `data_schema/`, and the loader rejects invalid records, duplicate

   ids, and dangling references.
2. API contract: every endpoint, paging, filters, errors, auth, and the discovery endpoints.
3. dlt extraction over real HTTP (`live_server` fixture) into DuckDB: every resource loads, row

   counts and fields match the data files, child tables are correct, and incremental runs load only
     changes.
4. Two dlt clients: dlt's verified source for the service, pointed at the mockup (fall back to a

   custom dlt source if redirecting it is too fragile), and the generic `rest_api` source
     (`tests/dlt_rest_api_config.py`).
