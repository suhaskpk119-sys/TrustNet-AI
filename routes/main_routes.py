from flask import Blueprint, render_template, flash, redirect, url_for
from sqlalchemy import func
from database.db import db
from database.models import Incident, Identifier, HistoricalMatch, IncidentIdentifier
from modules.incident_analyzer import get_identifier_records
from modules.risk_analyzer import assess_identifier

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def landing():
    """Public-facing 3D product landing page."""
    return render_template("landing.html")


@main_bp.get("/dashboard")
def dashboard():
    total_incidents = db.session.query(func.count(Incident.id)).scalar() or 0
    total_identifiers = db.session.query(func.count(Identifier.id)).scalar() or 0
    historical_matches = db.session.query(func.count(HistoricalMatch.id)).scalar() or 0
    # Evidence count is calculated independently from the evidence table.
    from database.models import Evidence
    total_evidence = db.session.query(func.count(Evidence.id)).scalar() or 0
    recent = Incident.query.order_by(Incident.created_at.desc()).limit(6).all()
    risk_summary = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0}
    for identifier in Identifier.query.all():
        _, records = get_identifier_records(identifier.identifier_type, identifier.normalized_value)
        band = assess_identifier(records)["risk_level"]
        risk_summary[band] += 1
    repeated_identifiers = db.session.query(Identifier.id).join(IncidentIdentifier).group_by(
        Identifier.id
    ).having(func.count(func.distinct(IncidentIdentifier.incident_id)) > 1).count()
    return render_template(
        "index.html", total_incidents=total_incidents, total_identifiers=total_identifiers,
        historical_matches=historical_matches, total_evidence=total_evidence, recent=recent,
        repeated_identifiers=repeated_identifiers, risk_summary=risk_summary
    )


@main_bp.get("/history")
def history():
    incidents = Incident.query.order_by(Incident.created_at.desc()).all()
    return render_template("history.html", incidents=incidents)


@main_bp.get("/about")
def about():
    return render_template("about.html")

@main_bp.post("/history/load-demo")
def load_demo():
    from seed_demo_data import seed
    added = seed()
    flash(f"Added {added} fictional incidents. Existing cases were preserved.")
    return redirect(url_for("main.history"), code=303)
