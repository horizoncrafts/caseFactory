# northstar-saas

A B2B analytics vendor reconciles paid subscriptions with CRM buyers.

[Scenario and data assumptions](scenario.md)

Run `docker compose up --build` from this directory. No repo or Python needed on the host.
Use any nonempty bearer token unless you set `MOCKUP_TOKEN` in the Compose environment.

| Service | Base URL | Sample list path |
|---|---|---|
| HubSpot | http://127.0.0.1:8111 | `/crm/v3/objects/contacts` |
| Stripe | http://127.0.0.1:8112 | `/v1/customers` |

```sh
curl -H 'Authorization: Bearer demo' 'http://127.0.0.1:8111/crm/v3/objects/contacts?limit=2'
docker compose down
```

Every service exposes `/__mockup/health` and `/__mockup/info`.
The tests and original version hashes are included in each copied mockup.
