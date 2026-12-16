# Harbor Learning

A training company joins learner enrollments with installment and sponsor billing.

## Entity map
- HubSpot contacts are prospects or buyers. A subset becomes Stripe customers.
- Stripe `metadata.hubspot_contact_id` is the authoritative join key; billing email
  is checked against the email of that exact contact. HubSpot does not store Stripe IDs.
- Stripe invoice `customer` links to the Stripe customer. Invoice dates follow customer creation;
  values are stored in currency minor units. Aggregate separately by currency.
- HubSpot companies are independent source objects, not a joined company hierarchy in this scope.

## Data assumptions
- Everything is synthetic and fixed-seed by construction. Domains end in `.example`.
- Cohorts: individual, sponsored, installment. Currencies: gbp, eur.
- Cases include unbilled contacts and paid, open and void invoices. No webhooks or writes.
- Practice: report paid value by CRM cohort and currency, then identify contacts with no
  billing account and customers with at least one open invoice.
