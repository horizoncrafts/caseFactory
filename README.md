# Case Factory

Case Factory builds **cases**: runnable mockups of a company's SaaS environment, used to test data
integration tools and to emulate sources for a data platform. A case starts with one
`docker compose up --build` and exposes mocked services that all serve one consistent dataset.

- **Mockup:** a FastAPI service that mimics one SaaS API, documents its source data schema, and ships a
  test suite that includes extraction with [dlt](https://dlthub.com).
- **Mockup Library** (`library/`): reusable mockups. Each has a content-hash version in its `VERSION` file.
- **Case** (`cases/<name>/`): a scenario, data, copies of the mockups, and a Compose file.
  Each copy includes its own `VERSION`. Library changes never alter an existing case.

## Layout

```
library/_template/   working example mockup; copy it to start a new one
library/mockups/     reusable service implementations
library/runtime/     runtime components
cases/_template/     starting files for a new case
cases/<name>/        standalone cases
skills/              agent workflows
scripts/             version and cross-service checks
```

## Building and upgrading cases

Ask an agent to [build a case](skills/build-case/SKILL.md) with a company scenario and the
services you need. To [upgrade a case](skills/upgrade-case/SKILL.md), name the case and
the mockups to replace. The agent tests a staged copy before changing the original.

To run a populated case, change to its directory and run `docker compose up --build`.
The case needs neither the repository nor Python on the host.

## Checks

Run `uv run scripts/version.py DIRECTORY` to compare a component's files with its `VERSION`.
After changing a library component, add `--write` to update its hash. Never restamp a case copy.
Its first line identifies the library content. Add notes about local changes below that line.
For a case copy, the version check stops for review if it finds notes or a hash mismatch.
The hash excludes `VERSION`, `CHANGELOG.md`, and caches. Different hashes do not imply an order.

`uv run scripts/check_references.py cases/NAME` checks `cross_references` in `case.yaml`.
Each rule requires every non-null scalar at `from` to appear at `to`. Paths use
`service.entity.field` and can traverse nested fields and arrays. A rule with no source values
fails. Use `cross_references: []` if the case declares no links.

## Development

Python 3.12+ and [uv](https://docs.astral.sh/uv/):

```bash
uv sync --locked
uv run pytest                                # repository checks
cd library/_template && uv run pytest        # a mockup's suite
```

Run each mockup's suite in its own pytest process; every mockup has its own `app` package.
See [Verify a case](skills/build-case/SKILL.md#verify-a-case) for staged and case data checks.

## Factory CLI

All commands use the locked development environment. The default verification mode runs the
copied dlt suites and starts the standalone case through Docker Compose. Compose uses a disposable
project for verification and shuts it down afterward. Use `--native` when you don't have Docker:
it runs the same suites and starts the same Uvicorn app factories on ephemeral loopback ports,
but **does not** test container builds, mounts, or networking.

```bash
uv sync --locked
uv run python -m scripts.case_factory verify northstar-saas
uv run python -m scripts.case_factory verify harbor-learning
uv run python -m scripts.case_factory build northstar-replay --demo northstar-saas --port-base 8211
uv run python -m scripts.case_factory upgrade northstar-replay hubspot
```

- [Northstar SaaS](cases/northstar-saas/) reconciles subscription invoices with CRM contacts.
- [Harbor Learning](cases/harbor-learning/) models training enrollment and installment billing.
  These are distinct deterministic synthetic datasets. Both expose the same documented, read-only
  HubSpot CRM v3 and Stripe v1 subsets. Both ship with generic dlt REST config and custom dlt
  extraction examples, with no live credentials or calls to either SaaS.

### Build a custom case

Author the scenario Markdown and one JSON array per entity (see the library mockups' schema
docs). Put this YAML specification beside the files, with relative paths interpreted from it:

```yaml
description: Reconcile CRM contacts with billing accounts.
scenario_file: scenario.md
services:
  hubspot: {data_dir: data/crm, port: 8211}
  stripe: {data_dir: data/billing, port: 8212}
cross_references:
  - from: stripe.customers.metadata.hubspot_contact_id
    to: hubspot.contacts.id
```

Run `uv run python -m scripts.case_factory build my-case --spec path/to/spec.yaml`.
The factory copies content-hashed library components, binds ports to loopback, and publishes a
new case only after staged verification. It refuses to overwrite an existing case. Use different
port ranges when running multiple cases simultaneously. To move a case to another machine, copy
the whole directory; its `compose.yaml` only references paths inside that directory.

`upgrade` replaces only named mockups after staging and verification; it preserves case data
and ports. It stops for an edited copy, ambiguous changelog history, or any schema change.
For upgrades needing a migration or preservation of local edits, follow the
[upgrade skill](skills/upgrade-case/SKILL.md) and review the staged diff first.
