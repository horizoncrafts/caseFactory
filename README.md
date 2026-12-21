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
scripts/             version hashing and cross-service checks
```

The reason for having mockups library is to:
- reduce work when building a case
- establish some consistency of a service mockups across cases.

## Building mockups

Ask an agent to [build a service mockup template](skills/build-service-mockup-template/SKILL.md)
for a SaaS service to add it under `library/mockups/`.

## Building cases

Ask an agent to [build a case](skills/build-case/SKILL.md) with a company scenario and the services you need.

To run a populated case, change to its directory and run `docker compose up --build`.
The case needs neither the repository nor Python on the host.

## Versioning and checks

Run `uv run scripts/version.py DIRECTORY --write` to update a directory's `VERSION` hash
after changing a mockup, runtime, or `_template` in `library/`. Omit `--write` to print the hash.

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
See [Verify a case](skills/build-case/SKILL.md#verify-a-case) for case checks.
