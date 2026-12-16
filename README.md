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

## Verify a case

From the repository root:

```bash
uv sync --locked
bash scripts/verify_case.sh northstar-saas
bash scripts/verify_case.sh harbor-learning
```

[Northstar SaaS](cases/northstar-saas/) reconciles subscription billing with CRM contacts.
[Harbor Learning](cases/harbor-learning/) models training enrollment and installment billing.
Both include their own versioned HubSpot and Stripe mockups and synthetic data.

The verifier checks case layout, cross-service links, and each mockup's live HTTP and dlt suites.
Add `--compose` to also build and start the case in an isolated Docker Compose project, check its
running endpoints, and shut it down. Native verification alone does not test the containers.
