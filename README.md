# Case Factory

Case Factory builds **cases**: runnable mockups of a company's SaaS environment, used to test data
integration tools and to emulate sources for a data platform. A case starts with one
`docker compose up` and exposes mocked services (HubSpot, Jira, ...) that all serve one consistent dataset.

- **Mockup:** a FastAPI service that mimics one SaaS API, documents its source data schema, and ships a
  test suite that includes extraction with [dlt](https://dlthub.com).
- **Mockup Library** (`library/`): reusable mockups. Each has a content-hash version in its `VERSION` file.
- **Case** (`cases/<name>/`): a scenario, the data for each mockup, *copies* of the mockup code with
  their versions recorded in `case.lock.yaml`, and a compose file. Cases never reference library code,
  so a case can't change under you.

## Layout

```
library/_template/   working example mockup; copy it to start a new one
library/mockups/     mockups (hubspot, jira)
library/runtime/     case-mcp: MCP server that runs inside every case
cases/               cases
skills/              agent skills: build a case, implement or upgrade a mockup, upgrade a case
```

## Development

Python 3.12+. With [uv](https://docs.astral.sh/uv/):

```bash
uv sync
cd library/_template && uv run pytest
```

Or with a plain venv:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r library/_template/requirements-test.txt
cd library/_template && pytest
```

Run each mockup's suite in its own pytest process; every mockup has its own `app` package.
