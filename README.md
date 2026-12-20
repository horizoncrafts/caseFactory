# Case Factory

Case Factory builds **cases**: runnable sets of mockups of a company's SaaS environment, used to test data  
integration tools and to emulate sources for a data platform. A case starts with one  
`docker compose up --build` and exposes mocked services that all serve mostly consistent data.

See [GLOSSARY.md](GLOSSARY.md) for project terminology (`case`, `mockup`, `service`, `VERSION`, etc.).

## Layout

```
library/_template/   working example mockup; copy it to start a new one
library/mockups/     reusable service implementations
library/runtime/     runtime pieces
cases/_template/     starting files for a new case
cases/<name>/        standalone cases
skills/              agent workflows
scripts/             version and cross-service checks
```

## Building and upgrading cases

Ask an agent to [build a case](skills/build-case/SKILL.md) with a company scenario and the services you need. To [upgrade a case](skills/upgrade-case/SKILL.md) for the more recent mockup versions, name the case and the mockups to replace. The agent tests a staged copy before changing the original.

To run a populated case, change to its directory and run `docker compose up --build`.
The case needs neither the repository nor Python on the host.

## Checks

Run `uv run scripts/version.py DIRECTORY` to compare a versioned directory's files with its `VERSION`.
After changing a mockup, runtime, or `_template` in `library/`, add `--write` to update its hash. Never restamp a case copy.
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
