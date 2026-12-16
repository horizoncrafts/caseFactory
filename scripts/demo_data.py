"""Deterministic, fictional CRM and billing scenarios for the case factory."""
from datetime import UTC, datetime, timedelta

PROFILES = {
    "northstar-saas": {
        "title": "Northstar Analytics",
        "description": "A B2B analytics vendor reconciles paid subscriptions with CRM buyers.",
        "domain": "northstar.example",
        "cohorts": ("monthly", "annual"),
        "contacts": 26,
        "billed": 21,
        "accounts": 5,
        "currencies": ("usd", "eur"),
        "base_amount": 12000,
        "epoch": datetime(2025, 1, 1, tzinfo=UTC),
        "statuses": ("paid", "paid", "open", "paid", "void"),
    },
    "harbor-learning": {
        "title": "Harbor Learning",
        "description": "A training company joins learner enrollments with installment and sponsor billing.",
        "domain": "harbor.example",
        "cohorts": ("individual", "sponsored", "installment"),
        "contacts": 33,
        "billed": 24,
        "accounts": 7,
        "currencies": ("gbp", "eur"),
        "base_amount": 5500,
        "epoch": datetime(2025, 4, 1, tzinfo=UTC),
        "statuses": ("open", "paid", "paid", "void", "paid", "open"),
    },
}

LINKS = [
    {"from": "stripe.customers.metadata.hubspot_contact_id", "to": "hubspot.contacts.id"},
    {"from": "stripe.customers.email", "to": "hubspot.contacts.properties.email"},
]


def dataset(profile):
    p = PROFILES[profile]
    epoch = p["epoch"]
    contacts, companies, customers, invoices = [], [], [], []
    def crm(identifier, properties, day):
        created = epoch + timedelta(days=day)
        return dict(id=str(identifier), properties=properties,
                    createdAt=created.isoformat().replace("+00:00", "Z"),
                    updatedAt=(created + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
                    archived=False)

    for i in range(1, p["accounts"] + 1):
        companies.append(crm(1000 + i, dict(name=f"{p['title']} Account {i:02d}",
                                          domain=f"account{i:02d}.{p['domain']}"), i))
    for i in range(1, p["contacts"] + 1):
        cohort = p["cohorts"][(i - 1) % len(p["cohorts"])]
        email = f"{cohort}.{i:03d}@{p['domain']}"
        contact = crm(2000 + i, dict(email=email, firstname=f"Contact{i:03d}", lastname=cohort.title()), i)
        contacts.append(contact)
        if i > p["billed"]:
            continue
        customer_id = f"cus_{i:04d}"
        customers.append(dict(id=customer_id, object="customer", email=email,
                              name=f"Contact{i:03d} {cohort.title()}",
                              created=int((epoch + timedelta(days=i)).timestamp()), livemode=False,
                              metadata={"hubspot_contact_id": contact["id"]}))
        periods = (1 if cohort == "annual" else 2) if profile == "northstar-saas" else (
            3 if cohort == "installment" else 1)
        currency = p["currencies"][i % len(p["currencies"])]
        for period in range(periods):
            index = len(invoices) + 1
            status = p["statuses"][(index - 1) % len(p["statuses"])]
            total = p["base_amount"] * (12 if cohort == "annual" else 1) + i * 100
            invoices.append(dict(id=f"in_{index:05d}", object="invoice", customer=customer_id,
                                 created=int((epoch + timedelta(days=i + 2 + period * 30)).timestamp()),
                                 livemode=False, currency=currency, status=status,
                                 total=total, amount_paid=total if status == "paid" else 0))
    validate_demo(contacts, customers, invoices)
    return {"hubspot": {"contacts": contacts, "companies": companies},
            "stripe": {"customers": customers, "invoices": invoices}}


def validate_demo(contacts, customers, invoices):
    by_id = {row["id"]: row for row in contacts}
    paid_to = {row["id"]: row for row in customers}
    for row in customers:
        contact = by_id[row["metadata"]["hubspot_contact_id"]]
        if contact["properties"]["email"] != row["email"]:
            raise ValueError(f"{row['id']}: CRM ID and email must identify the same contact")
    for row in invoices:
        if row["created"] < paid_to[row["customer"]]["created"]:
            raise ValueError(f"{row['id']}: invoice predates customer")
        expected_paid = row["total"] if row["status"] == "paid" else 0
        if row["amount_paid"] != expected_paid:
            raise ValueError(f"{row['id']}: inconsistent payment status and amount")


def scenario(profile):
    p = PROFILES[profile]
    return f"""# {p['title']}

{p['description']}

## Entity map
- HubSpot contacts are prospects or buyers. A subset becomes Stripe customers.
- Stripe `metadata.hubspot_contact_id` is the authoritative join key; billing email
  is checked against the email of that exact contact. HubSpot does not store Stripe IDs.
- Stripe invoice `customer` links to the Stripe customer. Invoice dates follow customer creation;
  values are stored in currency minor units. Aggregate separately by currency.
- HubSpot companies are independent source objects, not a joined company hierarchy in this scope.

## Data assumptions
- Everything is synthetic and fixed-seed by construction. Domains end in `.example`.
- Cohorts: {", ".join(p["cohorts"])}. Currencies: {", ".join(p["currencies"])}.
- Cases include unbilled contacts and paid, open and void invoices. No webhooks or writes.
- Practice: report paid value by CRM cohort and currency, then identify contacts with no
  billing account and customers with at least one open invoice.
"""
