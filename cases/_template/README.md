# replace-me

See [the scenario](scenario.md) for the business rules and shared identifiers.

## Run

Run `docker compose up --build` in this directory. Stop with `docker compose down`.
Each mockup reads its own `data/<service>/` at startup. Restart it after changing data.

## Services

List each service's local URL, authentication, and a sample request here.
`/__mockup/health` and `/__mockup/info` require no authentication.
Each `mockups/<service>/VERSION` records the source hash and any local changes.
