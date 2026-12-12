"""Populate TRUSTNET AI with explicitly synthetic demonstration records."""
from modules.demo_cases import expanded_cases
from database.db import db
from database.models import Incident, AuditLog
from modules.incident_analyzer import add_identifier
from datetime import datetime, timedelta



SAMPLES = [
    {
        "title": "Synthetic UPI collect-request report A", "category": "UPI / Payment Request",
        "description": "Synthetic demo record: the reporter describes an unexpected collect request. No real person or payment is represented.",
        "days_ago": 5, "upi": "demo.collect@fictional", "phone": "9000000001", "url": "https://pay-alert.example.com/verify",
        "status": "Unverified",
    },
    {
        "title": "Synthetic impersonation message report B", "category": "Impersonation",
        "description": "Synthetic demo record: a fictional support message requested an urgent payment.",
        "days_ago": 18, "upi": "demo.collect@fictional", "phone": "9000000002", "url": "https://helpdesk.example.net/login",
        "status": "Corroborated",
    },
    {
        "title": "Synthetic suspicious refund link report C", "category": "Suspicious Link",
        "description": "Synthetic demo record: an example refund link was shared in a fictional message.",
        "days_ago": 65, "upi": "oneoff.user@fictional", "phone": "9000000003", "url": "https://refund-check.example.org/claim",
        "status": "Unverified",
    },
    {
        "title": "Synthetic payment redirection report D", "category": "Payment Redirection",
        "description": "Synthetic demo record: a second fictional incident references the same phone as report A.",
        "days_ago": 2, "upi": "other.payee@fictional", "phone": "9000000001", "url": "https://sample-link.example.com/pay",
        "status": "Unverified",
    },
]

def seed():
    existing = {title for (title,) in db.session.query(Incident.title).filter_by(status="Seeded demo")}
    added = 0
    now = datetime.now()
    for row in [*SAMPLES, *expanded_cases()]:
        if row["title"] in existing:
            continue
        when = now - timedelta(days=row["days_ago"], minutes=added)
        amount = row.get("amount", 1250 + row["days_ago"])
        incident = Incident(title=row["title"], description=row["description"],
            category=row["category"], incident_date=when, created_at=when,
            transaction_date=when if amount is not None else None, amount=amount,
            transaction_reference=row.get("transaction_reference"),
            payment_method=row.get("payment_method", "UPI") + " (synthetic)",
            bank_provider="Demo provider (fictional)", status="Seeded demo")
        db.session.add(incident)
        db.session.flush()
        for kind in ("upi", "url", "phone"):
            if kind in row:
                value = ("+91" if kind == "phone" else "") + row[kind]
                add_identifier(incident.id, kind, value, "demo_seed", row["status"])
        added += 1
    if added:
        db.session.add(AuditLog(action="demo_seeded",entity_type="database",entity_id="synthetic-sample-set"))
        db.session.commit()
    return added


def initialize_demo():
    """Seed a blank demo once. Preserve intentional deletions and user cases."""
    if Incident.query.first() or AuditLog.query.filter_by(action="demo_seeded").first():
        return 0
    return seed()


if __name__ == "__main__":
    import os
    os.environ["TRUSTNET_SEED_CLI"] = "1"
    from app import app
    with app.app_context():
        print(f"Added {seed()} synthetic incidents.")


