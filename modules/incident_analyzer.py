from datetime import datetime
from database.db import db
from database.models import Identifier, IncidentIdentifier, HistoricalMatch, Relationship
from .identifier_extractor import extract_identifiers


def add_identifier(incident_id, identifier_type, normalized_value, source_type="user_report", verification_status="Unverified", evidence_id=None):
    if not normalized_value:
        return None
    identifier = Identifier.query.filter_by(identifier_type=identifier_type, normalized_value=normalized_value).first()
    if identifier is None:
        identifier = Identifier(identifier_type=identifier_type, normalized_value=normalized_value)
        db.session.add(identifier)
        db.session.flush()
    existing = IncidentIdentifier.query.filter_by(
        incident_id=incident_id, identifier_id=identifier.id,
        evidence_id=evidence_id, source_type=source_type
    ).first()
    if existing is None:
        association = IncidentIdentifier(
            incident_id=incident_id, identifier_id=identifier.id, evidence_id=evidence_id,
            source_type=source_type, verification_status=verification_status
        )
        db.session.add(association)
        db.session.flush()
    else:
        association = existing
    peers = [row.incident_id for row in IncidentIdentifier.query.filter_by(identifier_id=identifier.id).all() if row.incident_id != incident_id]
    for peer_id in set(peers):
        match = HistoricalMatch.query.filter_by(incident_id=incident_id, identifier_id=identifier.id, matched_incident_id=peer_id).first()
        if match is None:
            db.session.add(HistoricalMatch(incident_id=incident_id, identifier_id=identifier.id, matched_incident_id=peer_id))
        pair = sorted((incident_id, peer_id))
        rel = Relationship.query.filter_by(source_incident_id=pair[0], target_incident_id=pair[1], shared_identifier_id=identifier.id).first()
        if rel is None:
            db.session.add(Relationship(source_incident_id=pair[0], target_incident_id=pair[1], shared_identifier_id=identifier.id))
    return association


def persist_extracted_identifiers(incident_id, evidence_id, text):
    extracted = extract_identifiers(text)
    type_map = {"upi": "upi", "phone": "phone", "url": "url", "email": "email", "transaction_ref": "transaction_ref"}
    count = 0
    for category, values in extracted.items():
        identifier_type = type_map.get(category)
        if not identifier_type:
            continue
        for value in values:
            add_identifier(incident_id, identifier_type, value, "evidence_extracted", "Unverified", evidence_id)
            count += 1
    db.session.flush()  # The upload route commits the complete batch.
    return {"extracted": extracted, "identifier_count": count}


def get_identifier_records(identifier_type, normalized_value):
    identifier = Identifier.query.filter_by(identifier_type=identifier_type, normalized_value=normalized_value).first()
    if identifier is None:
        return None, []
    rows = IncidentIdentifier.query.filter_by(identifier_id=identifier.id).all()
    records = []
    for row in rows:
        incident = row.incident
        records.append({
            "incident_id": incident.id,
            "incident_title": incident.title,
            "category": incident.category,
            "incident_date": incident.incident_date.isoformat() if incident.incident_date else None,
            "created_at": incident.created_at,
            "source_type": row.source_type,
            "verification_status": row.verification_status,
            "evidence_id": row.evidence_id,
        })
    return identifier, records


def analyze_incident(incident):
    identifiers = []
    matches = []
    seen = set()
    for assoc in incident.incident_identifiers:
        ident = assoc.identifier
        key = (ident.identifier_type, ident.normalized_value)
        if key in seen:
            continue
        seen.add(key)
        other = IncidentIdentifier.query.filter(
            IncidentIdentifier.identifier_id == ident.id,
            IncidentIdentifier.incident_id != incident.id
        ).all()
        identifiers.append({"type": ident.identifier_type, "value": ident.normalized_value, "source": assoc.source_type, "verification_status": assoc.verification_status})
        for row in other:
            matches.append({"identifier_type": ident.identifier_type, "identifier": ident.normalized_value, "matched_incident_id": row.incident_id, "matched_title": row.incident.title})
    timeline = []
    evidence_extractions = []
    if incident.incident_date:
        timeline.append({"when": incident.incident_date.isoformat(), "event": "Incident date supplied by user", "source": "User-provided form"})
    if incident.transaction_date:
        timeline.append({"when": incident.transaction_date.isoformat(), "event": "Transaction date supplied by user", "source": "User-provided form"})
    for evidence in incident.evidence:
        timeline.append({"when": evidence.uploaded_at.isoformat(), "event": f"Evidence uploaded: {evidence.original_filename}", "source": "Platform upload timestamp"})
        if evidence.extracted_text:
            from .identifier_extractor import extract_identifiers
            extracted = extract_identifiers(evidence.extracted_text)
            if extracted["dates"] or extracted["amounts"]:
                evidence_extractions.append({
                    "filename": evidence.original_filename,
                    "dates": extracted["dates"],
                    "amounts": extracted["amounts"],
                })
            for raw_date in extracted["dates"]:
                parsed = None
                for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y"):
                    try:
                        parsed = datetime.strptime(raw_date, fmt)
                        break
                    except ValueError:
                        continue
                if parsed:
                    timeline.append({"when": parsed.isoformat(), "event": f"Date mentioned in {evidence.original_filename}", "source": "Evidence text; not independently verified"})
    timeline.sort(key=lambda item: item["when"])
    message_reviews = []
    from .message_analyzer import analyze_message
    for evidence in incident.evidence:
        extracted_text = (evidence.extracted_text or "").strip()
        if not extracted_text:
            continue
        try:
            review = analyze_message(extracted_text[:12000])
            message_reviews.append({
                "filename": evidence.original_filename,
                "score": review["score"],
                "risk_level": review["risk_level"],
                "indicators": review["indicators"],
                "explanation": review["explanation"],
            })
        except ValueError:
            continue
    missing_evidence = ["Bank/payment provider response", "Transaction confirmation or account statement"] if not incident.evidence else []
    for evidence in incident.evidence:
        if evidence.processing_status in {"Processing failed", "OCR unavailable", "No text found", "No embedded text found"}:
            missing_evidence.append(f"Readable text not available from {evidence.original_filename}; review the original file manually")
    return {
        "incident": incident,
        "identifiers": identifiers,
        "matches": matches,
        "timeline": timeline,
        "message_reviews": message_reviews,
        "evidence_extractions": evidence_extractions,
        "missing_evidence": missing_evidence,
    }
