from flask import Blueprint, jsonify, request, current_app, render_template
from werkzeug.utils import secure_filename
from database.db import db
from database.models import AuditLog, IncidentIdentifier, Incident
from modules.identifier_extractor import normalize_upi, normalize_phone, normalize_url
from modules.incident_analyzer import get_identifier_records
from modules.risk_analyzer import assess_identifier, risk_band
from modules.qr_scanner import decode_qr_image, parse_qr_payload
from modules.url_analyzer import analyze_url
from modules.message_analyzer import analyze_message
from modules.file_storage import validate_file
from ml.predictor import predict_transaction, ModelNotReadyError

before_bp = Blueprint("before", __name__)


def _format_records(records):
    return [{**row, "created_at": row["created_at"].isoformat() if row.get("created_at") else None} for row in records]


def _identifier_result(kind, normalized, extra_indicators=None):
    identifier, records = get_identifier_records(kind, normalized)
    risk = assess_identifier(records, extra_indicators=extra_indicators)
    risk["matching_records"] = _format_records(records)
    related = []
    incident_ids = sorted({row["incident_id"] for row in records})
    for incident_id in incident_ids:
        incident = db.session.get(Incident, incident_id)
        if incident:
            for assoc in incident.incident_identifiers:
                related.append({"incident_id": incident_id, "type": assoc.identifier.identifier_type, "value": assoc.identifier.normalized_value})
    risk.update({
        "identifier_type": kind,
        "identifier": normalized,
        "report_count": len(incident_ids),
        "related_identifiers": related,
        "source_note": "Matches are drawn only from this TRUSTNET AI demo database; no bank, telecom or government registry is queried.",
        "recommendations": [
            "Independently confirm the recipient through a trusted channel before paying.",
            "Never share an OTP, UPI PIN, password or CVV.",
            "Use your bank/payment provider's official app or contact channel if unsure.",
        ] if records else ["No matching reports found in the available sources checked. This does not guarantee that the identifier is safe.", "Verify the recipient independently before paying."],
    })
    return risk


@before_bp.get("/before-fraud")
def before_fraud():
    return render_template("before_fraud.html")


@before_bp.post("/api/check-upi")
def check_upi():
    data = request.get_json(silent=True) or request.form
    try:
        value = normalize_upi(data.get("upi_id", ""))
        result = _identifier_result("upi", value)
        db.session.add(AuditLog(action="upi_check", entity_type="identifier", entity_id=value))
        db.session.commit()
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@before_bp.post("/api/check-phone")
def check_phone():
    data = request.get_json(silent=True) or request.form
    try:
        value = normalize_phone(data.get("phone", ""))
        result = _identifier_result("phone", value)
        db.session.add(AuditLog(action="phone_check", entity_type="identifier", entity_id="masked"))
        db.session.commit()
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@before_bp.post("/api/check-url")
def check_url():
    data = request.get_json(silent=True) or request.form
    try:
        analysis = analyze_url(data.get("url", ""))
        result = _identifier_result("url", analysis["normalized_url"], analysis["indicators"])
        result["url_analysis"] = analysis
        db.session.add(AuditLog(action="url_check", entity_type="identifier", entity_id=analysis["host"]))
        db.session.commit()
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@before_bp.post("/api/analyze-message")
def analyze_message_api():
    data = request.get_json(silent=True) or request.form
    try:
        result = analyze_message(data.get("message", ""))
        extracted = result["extracted_identifiers"]
        matched = {}
        strongest_history_score = 0
        for identifier_type in ("upi", "phone", "url"):
            for value in extracted.get(identifier_type, []):
                _, records = get_identifier_records(identifier_type, value)
                if not records:
                    continue
                strongest_history_score = max(strongest_history_score, assess_identifier(records)["score"])
                for record in records:
                    key = (record["incident_id"], identifier_type, value)
                    matched[key] = {**record, "identifier_type": identifier_type, "identifier": value}
        matching_records = list(matched.values())
        history_contribution = min(25, round(strongest_history_score * 0.25)) if matching_records else 0
        combined_score = min(100, result["score"] + history_contribution)
        reasons = [f"{item['label']} (+{item['points']})." for item in result["indicators"]]
        if matching_records:
            reasons.append(f"Extracted identifiers match {len({r['incident_id'] for r in matching_records})} distinct incident record(s) in the local demo database (+{history_contribution} historical signal points).")
        else:
            reasons.append("No matching reports found in the available sources checked for extracted UPI IDs, phone numbers or URLs.")
        result.update({
            "score": combined_score,
            "risk_level": risk_band(combined_score),
            "reasons": reasons,
            "matching_records": _format_records(matching_records),
            "source_information": "Message wording is reviewed with local rules. Historical matches are limited to this TRUSTNET AI SQLite demo database; no external registry is queried.",
            "limitations": [
                "Message patterns and scores are prototype heuristics, not proof of fraud or a statistically validated probability.",
                "Extracted identifiers and historical complaints may be incomplete or unverified.",
                "No matching report does not guarantee that a message or identifier is safe.",
            ],
        })
        db.session.add(AuditLog(action="message_analysis", entity_type="message", entity_id=None))
        db.session.commit()
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@before_bp.post("/api/scan-qr")
def scan_qr():
    uploaded = request.files.get("qr_image")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Choose a QR image to scan."}), 400
    try:
        # Flask enforces MAX_CONTENT_LENGTH for the full request body.
        raw_data = uploaded.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
        if len(raw_data) > current_app.config["MAX_CONTENT_LENGTH"]:
            raise ValueError("The QR image exceeds the maximum upload size.")
        filename, ext = validate_file(uploaded.filename, raw_data, {"png", "jpg", "jpeg"})
        payload = decode_qr_image(raw_data)
        decoded = parse_qr_payload(payload)
        if decoded.get("fields", {}).get("payee_upi_id"):
            try:
                upi = normalize_upi(decoded["fields"]["payee_upi_id"])
                decoded["upi_assessment"] = _identifier_result("upi", upi)
            except ValueError:
                decoded["upi_assessment"] = {"error": "Decoded payee field is not a recognised UPI ID format."}
        db.session.add(AuditLog(action="qr_scan", entity_type="qr_image", entity_id=secure_filename(filename)))
        db.session.commit()
        return jsonify(decoded)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503


@before_bp.post("/api/predict-transaction")
def predict_transaction_api():
    data = request.get_json(silent=True) or request.form
    try:
        result = predict_transaction(
            transaction_type=data.get("type", ""),
            amount=data.get("amount", ""),
            step=data.get("step", ""),
        )
        db.session.add(AuditLog(action="paysim_transaction_prediction", entity_type="transaction", entity_id=None))
        db.session.commit()
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except ModelNotReadyError as exc:
        return jsonify({"error": str(exc)}), 503
