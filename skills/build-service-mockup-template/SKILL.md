---
name: build-service-mockup-template
description: Creates a new reusable service mockup under library/mockups/ by researching the real SaaS API, Fivetran connector schema docs, and dlt source code, then adapting library/_template/ to match the service. Use when adding a new service mockup or mockup template to the library.
---

# Build a service mockup template

Read `README.md`, `GLOSSARY.md`, and `AGENTS.md` at the repo root.

## 1. Check whether the service mockup already exists

Choose a lowercase service directory name with letters, digits, and internal dashes (matching the
service's canonical slug). Inspect `library/mockups/` before doing anything else:

- If `library/mockups/<service>` already exists, **stop**.
- If there is any doubt—such as an existing mockup under an alias, sibling product, or different
  API edition, or ambiguity about which vendor product/API is requested—**stop and report to the
  user** before creating anything.

## 2. Research the service

Before designing schemas or writing code, study the real service from three sources:

1. **Published API documentation**: API versioning, auth scheme and headers, base paths, read
   endpoints, request/response envelopes, pagination protocol, incremental/filter parameters,
   error shapes, and core entity schemas.
2. **Fivetran connector documentation**: e.g.
   `https://fivetran.com/docs/connectors/applications/<service>#schemainformation` (search if the
   URL slug differs). Use its ERD and schema notes to identify the core entities, primary keys,
   foreign-key relationships, and nested child structures analytics pipelines expect.
3. **`dlt` code**: inspect `dlt`'s verified sources (e.g. `dlt-hub/verified-sources`) and installed
   `dlt` packages to see whether a verified source exists for the service, which endpoints, query
   parameters, pagination, incremental cursors, and auth/base-URL hooks it uses, and whether it
   can be pointed cleanly at a local mockup or requires a custom `dlt` source fallback.

If the service has multiple large product suites or an ambiguous entity scope, report findings and
confirm scope with the user before implementing.

## 3. Create `library/mockups/<service>/`

Use `library/_template/` as a starting reference, **not a rigid mold**. Keep the library invariants
from `AGENTS.md`, and adapt everything else to fit the real service:

- **Keep required conventions**: self-contained directory (no cross-mockup or repo imports),
  read-only store loaded from `/data` (`MOCKUP_DATA_DIR`), JSON Schema (`data_schema/`) and
  internal reference validation at startup, unauthenticated `/__mockup/health` and `/__mockup/info`,
  container on port `8000` running `uvicorn --factory app.main:create_app`, `mockup.yaml` with a
  distinct suggested host `port` (check existing mockups in `library/mockups/`), `docs/SCHEMA.md`,
  `templates/` with more records than one page, and the four-layer `tests/` suite deriving expected
  values from the data files.
- **Adapt to the real API**: mirror the real service's auth mechanism (accepting any valid
  credential unless `MOCKUP_TOKEN` or a service-appropriate env var is set), URL paths and API
  versioning, pagination style, response envelopes, nested field shapes, error payloads, and
  read/search HTTP methods (e.g., read-only `POST` search endpoints when the real API uses them).
- **Keep it code-light**: implement the core read/extract surface needed by ELT tools; omit
  write/admin endpoints. Keep `requirements.txt` and `requirements-test.txt` self-contained.

Populate:
- `mockup.yaml`, `Dockerfile`, `.dockerignore`, `requirements.txt`, `requirements-test.txt`,
  `pytest.ini`, and `README.md`
- `app/` (routers, store, auth, paging, error shapes, `/__mockup/*`)
- `data_schema/<entity>.schema.json` (Draft 2020-12 JSON Schemas)
- `templates/<entity>.json` (complete, internally consistent example dataset > 1 page per entity)
- `docs/SCHEMA.md` (entity table, fields, types, references, incremental cursors)
- `tests/` (data schema, API contract, live-HTTP `dlt` `rest_api` client in
  `tests/dlt_rest_api_config.py`, and second `dlt` client—verified source pointed at the mockup or
  a custom `dlt` source)

## 4. Stamp version, changelog, and verify

From the repo root, stamp `VERSION`, then write the initial `CHANGELOG.md` entry headed with the
printed hash (noting the mocked API version, entities, and any deliberate deviations from
`library/_template/`):

```bash
uv run scripts/version.py "library/mockups/$service" --write
```

Run the checks below and stop at the first failure. Run the mockup suite in its own pytest process:

```bash
(
set -e
uv sync --locked
(cd "library/mockups/$service" && uv run pytest -q)
uv run pytest -q
)
```

Verify the container builds and serves `templates/` read-only:

```bash
name="mockup-${service}-check-$$"
docker build -t "$name" "library/mockups/$service"
docker run -d --rm --name "$name" -p 127.0.0.1::8000 \
  -v "$PWD/library/mockups/$service/templates:/data:ro" "$name"
```

Check `/__mockup/health`, `/__mockup/info`, and an authenticated list request against the
published port (from `docker port "$name" 8000`), verifying version, entity counts, and returned
records. Stop the container with `docker stop "$name"` (and remove the check image if desired) even
if a check fails.

Report the mockup path, researched sources, implemented entities/endpoints, version hash, test
results, and any assumptions or deviations from the real API.
