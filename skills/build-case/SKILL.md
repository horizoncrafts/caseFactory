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

The CLI automates staging and checks: `uv run python -m scripts.case_factory verify NAME`.
Use `build NAME --spec PATH` for pre-authored scenario and data, or `build NAME --demo PROFILE`
for a deterministic example. See the root README for the YAML format.

## Verify a case

From the repo root, set `case_dir` to the absolute path of the case or staged copy.
Stop at the first failure. Run each copied suite in its own process.

```bash
(
set -e
uv sync --locked
CASE_DIR="${case_dir:?set the absolute case path}" uv run pytest -q tests/test_cases.py
python_bin="$PWD/.venv/bin/python"
for mockup in "$case_dir"/mockups/*/; do
  service=$(basename "$mockup")
  (cd "$mockup" && MOCKUP_DATA_DIR="$case_dir/data/$service" "$python_bin" -m pytest -q)
done
)
```

The layout test includes the cross-service check. Confirm the dlt tests ran against the
case data. In the case directory, use a fresh Compose project name for this test.
Never stop an existing project to free a port.

```bash
project="case-check-$$"
docker compose -p "$project" config --quiet && docker compose -p "$project" up --build --wait
```

Check `/__mockup/health`, `/__mockup/info`, and an authenticated list request for each
service. Compare the version's first line, entity counts, and returned records to the
copied files. Run `docker compose -p "$project" down` even if startup fails.
