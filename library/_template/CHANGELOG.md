# Changelog

Entries are headed by the version hash from `VERSION`, newest first.
Mark entries that change `data_schema/` with **Data schema change** and describe how to migrate case data.

## unversioned

- Removed `PATCH /v1/items/{id}`. Mockups are read-only. The incremental dlt test now runs once
  from a cursor in the middle of the data and checks that dlt sends it as `updated_since`.
- Initial template.
