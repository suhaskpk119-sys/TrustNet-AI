from datetime import datetime, timezone
from .db import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Incident(db.Model):
    __tablename__ = "incidents"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    category = db.Column(db.String(80), nullable=False, default="Other")
    incident_date = db.Column(db.DateTime, nullable=True)
    transaction_date = db.Column(db.DateTime, nullable=True)
    amount = db.Column(db.Float, nullable=True)
    payment_method = db.Column(db.String(80), nullable=True)
    bank_provider = db.Column(db.String(120), nullable=True)
    transaction_reference = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(40), nullable=False, default="Submitted")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    evidence = db.relationship("Evidence", back_populates="incident", cascade="all, delete-orphan")
    incident_identifiers = db.relationship(
        "IncidentIdentifier", back_populates="incident", cascade="all, delete-orphan"
    )


class Evidence(db.Model):
    __tablename__ = "evidence"

    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_type = db.Column(db.String(32), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    processing_status = db.Column(db.String(60), nullable=False, default="Pending")
    processing_error = db.Column(db.String(500), nullable=True)
    ocr_confidence = db.Column(db.Float, nullable=True)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    incident = db.relationship("Incident", back_populates="evidence")
    incident_identifiers = db.relationship("IncidentIdentifier", back_populates="evidence")


class Identifier(db.Model):
    __tablename__ = "identifiers"
    __table_args__ = (
        db.UniqueConstraint("identifier_type", "normalized_value", name="uq_identifier_type_value"),
    )

    id = db.Column(db.Integer, primary_key=True)
    identifier_type = db.Column(db.String(40), nullable=False, index=True)
    normalized_value = db.Column(db.String(320), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class IncidentIdentifier(db.Model):
    __tablename__ = "incident_identifiers"
    __table_args__ = (
        db.Index("ix_incident_identifier_pair", "incident_id", "identifier_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    identifier_id = db.Column(db.Integer, db.ForeignKey("identifiers.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = db.Column(db.Integer, db.ForeignKey("evidence.id", ondelete="SET NULL"), nullable=True)
    source_type = db.Column(db.String(40), nullable=False, default="user_report")
    verification_status = db.Column(db.String(40), nullable=False, default="Unverified")
    extracted_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    incident = db.relationship("Incident", back_populates="incident_identifiers")
    identifier = db.relationship("Identifier")
    evidence = db.relationship("Evidence", back_populates="incident_identifiers")


class HistoricalMatch(db.Model):
    __tablename__ = "historical_matches"
    __table_args__ = (
        db.UniqueConstraint("incident_id", "identifier_id", "matched_incident_id", name="uq_historical_match"),
    )

    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    identifier_id = db.Column(db.Integer, db.ForeignKey("identifiers.id", ondelete="CASCADE"), nullable=False)
    matched_incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    match_type = db.Column(db.String(60), nullable=False, default="Shared identifier")
    match_timestamp = db.Column(db.DateTime, nullable=False, default=utcnow)


class Relationship(db.Model):
    __tablename__ = "relationships"
    __table_args__ = (
        db.UniqueConstraint(
            "source_incident_id", "target_incident_id", "shared_identifier_id",
            name="uq_relationship_pair_identifier"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    source_incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    target_incident_id = db.Column(db.Integer, db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    shared_identifier_id = db.Column(db.Integer, db.ForeignKey("identifiers.id", ondelete="CASCADE"), nullable=False)
    relationship_type = db.Column(db.String(60), nullable=False, default="Shared identifier")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(60), nullable=False)
    entity_id = db.Column(db.String(80), nullable=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class User(db.Model):
    """Local workspace account. Records remain shared in this hackathon prototype."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class EvidenceDigest(db.Model):
    """Separate table keeps earlier SQLite installations readable."""
    __tablename__ = "evidence_digests"
    evidence_id = db.Column(db.Integer, db.ForeignKey("evidence.id"), primary_key=True)
    sha256 = db.Column(db.String(64), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    evidence = db.relationship("Evidence", backref=db.backref(
        "digest", uselist=False, cascade="all, delete-orphan"))
