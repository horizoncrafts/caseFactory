# Example SaaS mockup (template)

Working skeleton for new mockups. It mocks a tiny "Example SaaS" API with `categories` and `items`,
and demonstrates every library convention: manifest, data loading and validation, bearer auth,
error shape, cursor paging, an incremental filter, an in-memory write, discovery endpoints,
and the four-layer test suite.

To start a new mockup, copy this directory to `library/mockups/<name>/` and replace the example
entities, routers, schemas, templates, docs, and tests with the real service's.

## API

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/v1/categories` | `limit` (1-100, default 10), `after` cursor |
| GET | `/v1/categories/{id}` | |
| GET | `/v1/items` | `limit`, `after`, `updated_since` (inclusive) |
| GET | `/v1/items/{id}` | |
| PATCH | `/v1/items/{id}` | `name`, `price`, `tags`; bumps `updated_at`; in memory only |
| GET | `/__mockup/info` | No auth. Name, version, API versions, entity counts |
| GET | `/__mockup/health` | No auth |

`/v1` endpoints require `Authorization: Bearer <token>`. Any token works unless `MOCKUP_TOKEN` is set.

## Run

```bash
docker build -t mockup-example .
docker run --rm -p 8000:8000 -v "$PWD/templates:/data:ro" mockup-example
```

## Test

Run from this directory, one mockup per pytest process (every mockup has its own `app` package):

```bash
pip install -r requirements-test.txt
pytest                                  # against templates/
MOCKUP_DATA_DIR=/path/to/case/data/example pytest   # against a case's data
```
