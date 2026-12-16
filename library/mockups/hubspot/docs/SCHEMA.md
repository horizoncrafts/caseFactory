# HubSpot CRM mockup: data and API

| File | Primary key | Fields |
|---|---|---|
| `contacts.json` | `id` (numeric string) | `properties.email`, `firstname`, `lastname`; `createdAt`, `updatedAt`, `archived` |
| `companies.json` | `id` (numeric string) | `properties.name`, `domain`; `createdAt`, `updatedAt`, `archived` |

Both files must be present. Timestamps are ISO/RFC 3339; properties belong to the nested object.
GET `/crm/v3/objects/{contacts|companies}` returns `results` and conditionally `paging.next.after`.
GET `/crm/v3/objects/{type}/{id}` retrieves one. Both accept `properties` and `archived`;
list additionally accepts `limit` (1–100) and `after`. The ID is the stable cursor.
Authenticate with a nonempty bearer token. No mutation, associations, search or OAuth.
Contract reference: [HubSpot CRM objects API](https://developers.hubspot.com/docs/api-reference/crm-contacts-v3/basic/get-crm-v3-objects-contacts).
