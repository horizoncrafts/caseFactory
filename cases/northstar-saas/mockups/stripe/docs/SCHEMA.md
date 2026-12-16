# Stripe billing mockup: data and API

| File | Primary key | Fields |
|---|---|---|
| `customers.json` | `id` (`cus_…`) | `object`, `email`, `name`, `created`, `livemode`, `metadata.hubspot_contact_id` |
| `invoices.json` | `id` (`in_…`) | `object`, `customer` (customer ID), `created`, `livemode`, `currency`, `status`, `total`, `amount_paid` |

Both files must be present. Times are Unix seconds UTC and amounts are integer minor units.
GET `/v1/{customers|invoices}` returns `object: list`, `url`, `data` and `has_more`,
newest first. It accepts `limit`, `starting_after`, `ending_before`, `created[gte]`,
and `created[lt]`; additionally `email` on customers and `customer` or `status` on invoices.
GET `/v1/{resource}/{id}` retrieves one. Authenticate with a nonempty bearer token.
Only the fields and filters documented here are implemented; no payments, mutations,
expanded objects, invoice line items, version negotiation or webhooks.
References: [customers](https://docs.stripe.com/api/customers/list),
[invoices](https://docs.stripe.com/api/invoices/list), [pagination](https://docs.stripe.com/api/pagination).
