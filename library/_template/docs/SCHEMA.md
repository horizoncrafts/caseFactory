# Example SaaS mockup: source data

The mockup reads one JSON file per entity from its data directory (`/data` in the container, `MOCKUP_DATA_DIR` elsewhere).
Each file holds a JSON array of records. Records are validated against `data_schema/<entity>.schema.json` at startup,
and the mockup refuses to start if any record is invalid or references a missing record.

| File | Entity | Id field | References |
| --- | --- | --- | --- |
| `categories.json` | Category | `id` | none |
| `items.json` | Item | `id` | `category_id` points to `categories.id` |

## categories.json

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | string | yes | Unique. |
| `name` | string | yes | |

## items.json

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | string | yes | Unique. |
| `name` | string | yes | |
| `category_id` | string | yes | Must match a category `id`. |
| `price` | number | yes | Non-negative. |
| `tags` | string[] | no | Loaded by dlt into the `items__tags` child table. |
| `created_at` | RFC 3339 date-time | yes | |
| `updated_at` | RFC 3339 date-time | yes | Incremental cursor (`updated_since` query parameter). |

See `templates/` for a complete example dataset.
