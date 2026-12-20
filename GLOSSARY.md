# Glossary

## Core

- **Case** (`cases/<name>/`): Standalone runnable SaaS environment with a scenario, data, copied mockups (and any runtime pieces), and `compose.yaml`. Starts with `docker compose up --build`.
- **Mockup**: Self-contained, read-only FastAPI service (port `8000`) that mimics one SaaS API and validates its data at startup.
- **Mockup Library** (`library/`): Reusable mockups, runtime pieces, and `_template/`. Changes here never alter existing cases.
- **Runtime** (`library/runtime/`): Reusable non-mockup piece copied into a case to support running it.
- **Service**: A named mockup instance inside a case—used as the `compose.yaml` key, directory name under `mockups/` and `data/`, and prefix in `cross_references`.

## Files

- **Template** (`library/_template/`, `cases/_template/`): Starting skeleton copied to create a new mockup or case.
- **Example dataset** (`templates/` inside a mockup): Sample entity JSON files sized larger than one page.
- **Manifest** (`mockup.yaml`, `case.yaml`): Metadata file—`mockup.yaml` declares a mockup's API versions, port, entities, and internal references; `case.yaml` declares a case's name, description, and `cross_references`.
- **Scenario** (`scenario.md`): Company narrative, constraints/assumptions, and shared entity map across services.
- **Discovery endpoints** (`/__mockup/health`, `/__mockup/info`): Unauthenticated endpoints on every mockup reporting health, version, API versions, and entity counts.

## Versioning

- **Version / content hash** (`VERSION`): 12-character SHA-256 hash of a versioned directory's files (excluding `VERSION`, `CHANGELOG.md`, and caches) on line 1 of `VERSION`. Hashes identify content, not order.
- **Stamp** (`uv run scripts/version.py DIRECTORY --write`): Writing a library mockup, runtime, or `_template` directory's current content hash to `VERSION`. Never run on case copies.
- **Case copy**: Standalone copy of a library mockup or runtime under `cases/<name>/mockups/` or `cases/<name>/runtime/`. Never symlinked to `library/`.
- **Annotation**: Notes below line 1 of a case copy's `VERSION` describing local edits. Stops version checks until reviewed and approved.
- **Staged copy**: Temporary full copy of a case used during `upgrade-case` to test upgrades and migrations before touching the original.
- **Data schema change**: Flag in a mockup's `CHANGELOG.md` marking a `data_schema/` change and how to migrate case data.

## Data & validation

- **Entity**: A resource type served by a mockup, stored as a JSON array in `<entity>.json` under `/data` (`MOCKUP_DATA_DIR`).
- **Data schema** (`data_schema/<entity>.schema.json`): JSON Schema each entity record is validated against at startup.
- **Internal reference** (`references` in `mockup.yaml`): Within-mockup link between entities, checked at startup.
- **Cross-reference** (`cross_references` in `case.yaml`): Cross-service link (`from` -> `to` using `service.entity.field` paths), checked by `scripts/check_references.py`.

## Workflows

- **Skill** (`skills/<name>/SKILL.md`): Agent workflow (`build-case`, `upgrade-case`).
- **Mockup test suite** (`tests/`): Four-layer pytest suite (data schema, API contract, live-HTTP `dlt` to DuckDB, two `dlt` clients) run per mockup and reusable against case data via `MOCKUP_DATA_DIR`.
