---
name: build-case
description: Builds a new standalone Case Factory case from a company scenario. Use to assemble library mockups, write consistent data, and verify the case with Docker Compose and dlt.
---

# Build a case

Read `README.md` and `AGENTS.md` at the repo root. For an existing case, use
[upgrade-case](../upgrade-case/SKILL.md) to replace mockups.

1. Choose a lowercase name with letters, digits, and internal dashes. Stop if `cases/NAME`
   already exists. Copy `cases/_template/` to `cases/NAME/`. Replace `replace-me` in
   `case.yaml`, `compose.yaml`, and `README.md`.
2. Fill `scenario.md` before writing records. Map shared people, companies, and events
   to identifiers in each service. Record assumptions when the request leaves details open.
3. For each service, run `uv run scripts/version.py library/mockups/SERVICE`.
   Stop on a stale or unavailable mockup. Copy the whole directory into the case's
   `mockups/SERVICE/`, including `VERSION`, tests, and schemas. Omit caches, virtual
   environments, and local databases. Never link to the library. Check the copy's hash.
4. Follow the example in `compose.yaml`. Use the service directory name as the key.
   Publish port 8000 on a distinct free host port. Mount `./data/SERVICE:/data:ro`.
   Document the URL, auth, and a sample request in the case README.
5. Write one JSON array per entity under `data/SERVICE/` using the copied `docs/SCHEMA.md`
   and `templates/`. Use the scenario's entity map across services. Add `cross_references`
   in `case.yaml` for links with actual values. Check other business constraints separately.
6. Run the checks below. Report the case path, service URLs, test results, and assumptions.

## Verify a case

Run from the repo root, using a case name or a path to a staged case:

```bash
uv sync --locked
bash scripts/verify_case.sh NAME --compose
```

Without `--compose`, this checks layout, data, cross-service references and dlt over live
HTTP without testing containers. With it, the script starts an isolated Compose project,
checks each service's startup, discovery and sample list responses, then tears it down.
Never stop an existing project to free a port.
