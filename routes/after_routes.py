import hashlib
import math
from database.models import EvidenceDigest
from datetime import datetime
import tempfile
import os
from pathlib import Path
from flask import Blueprint, jsonify, request, current_app, render_template, send_file, abort
from werkzeug.exceptions import RequestEntityTooLarge
from database.db import db
from database.models import Incident, Evidence, AuditLog
from modules.file_storage import validate_file, store_bytes
from modules.ocr_engine import extract_evidence_text
from modules.incident_analyzer import add_identifier, persist_extracted_identifiers, analyze_incident
from modules.identifier_extractor import normalize_upi, normalize_phone, normalize_url, normalize_transaction_reference, extract_identifiers
from modules.report_generator import generate_complaint_pdf

after_bp = Blueprint("after", __name__)


def _parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        raise ValueError("Dates must use YYYY-MM-DD or a valid date/time value.")


def _payload():
    return request.get_json(silent=True) or request.form


@after_bp.get("/after-fraud")
def after_fraud():
    recent = Incident.query.order_by(Incident.created_at.desc()).limit(8).all()
    demos = Incident.query.filter_by(status="Seeded demo").order_by(Incident.title).all()
    return render_template("after_fraud.html", recent=recent, demos=demos)


@after_bp.post("/api/incidents")
def create_incident():
    data = _payload()
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or len(title) > 180:
        return jsonify({"error": "Incident title is required and must be 180 characters or fewer."}), 400
    if len(description) > 12000:
        return jsonify({"error": "Description must be 12,000 characters or fewer."}), 400
    try:
        amount_raw = str(data.get("amount") if data.get("amount") is not None else "").strip()
        amount = float(amount_raw) if amount_raw else None
        if amount is not None and (not math.isfinite(amount) or amount < 0 or amount > 100000000000):
            raise ValueError("Enter a valid transaction amount.")
        incident = Incident(
            title=title, description=description, category=(data.get("category") or "Other")[:80],
            incident_date=_parse_date(data.get("incident_date")),
            transaction_date=_parse_date(data.get("transaction_date")), amount=amount,
            payment_method=(data.get("payment_method") or "")[:80] or None,
            bank_provider=(data.get("bank_provider") or "")[:120] or None,
            transaction_reference=(data.get("transaction_reference") or "")[:120] or None,
        )
        db.session.add(incident)
        db.session.flush()
        candidates = [
            ("upi", data.get("suspected_upi", "")),
            ("phone", data.get("suspected_phone", "")),
            ("url", data.get("suspected_url", "")),
            ("transaction_ref", data.get("transaction_reference", "")),
        ]
        for kind, raw in candidates:
            if not str(raw or "").strip():
                continue
            try:
                if kind == "upi":
                    normalized = normalize_upi(raw)
                elif kind == "phone":
                    normalized = normalize_phone(raw)
                elif kind == "url":
                    normalized = normalize_url(raw)
                else:
                    normalized = normalize_transaction_reference(raw)
                add_identifier(incident.id, kind, normalized, "user_report", "Unverified")
            except ValueError as exc:
                if kind == "transaction_ref":
                    # Keep the user-entered transaction reference in the case record;
                    # only index it when it matches the reference-like format.
                    continue
                db.session.rollback()
                return jsonify({"error": f"Invalid {kind} identifier: {exc}"}), 400
        db.session.add(AuditLog(action="incident_created", entity_type="incident", entity_id=str(incident.id)))
        db.session.commit()
        return jsonify({"message": "Incident registered.", "incident_id": incident.id, "next_url": f"/incidents/{incident.id}"}), 201
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Incident creation failed")
        return jsonify({"error": "The incident could not be saved. Check the supplied values and try again."}), 500


@after_bp.get("/api/incidents")
def list_incidents():
    incidents = Incident.query.order_by(Incident.created_at.desc()).all()
    return jsonify([{"id": i.id, "title": i.title, "category": i.category, "status": i.status, "created_at": i.created_at.isoformat()} for i in incidents])


@after_bp.get("/api/incidents/<int:incident_id>")
def incident_json(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        return jsonify({"error": "Incident not found."}), 404
    analysis = analyze_incident(incident)
    return jsonify({
        "id": incident.id, "title": incident.title, "description": incident.description,
        "category": incident.category, "status": incident.status,
        "incident_date": incident.incident_date.isoformat() if incident.incident_date else None,
        "transaction_date": incident.transaction_date.isoformat() if incident.transaction_date else None,
        "amount": incident.amount, "payment_method": incident.payment_method,
        "bank_provider": incident.bank_provider, "transaction_reference": incident.transaction_reference,
        "created_at": incident.created_at.isoformat(),
        "evidence": [{"id": e.id, "filename": e.original_filename, "file_type": e.file_type, "status": e.processing_status, "uploaded_at": e.uploaded_at.isoformat(), "ocr_confidence": e.ocr_confidence, "processing_error": e.processing_error} for e in incident.evidence],
        "identifiers": analysis["identifiers"], "matches": analysis["matches"], "timeline": analysis["timeline"],
        "message_reviews": analysis["message_reviews"], "evidence_extractions": analysis["evidence_extractions"],
    })


@after_bp.get("/incidents/<int:incident_id>")
def incident_details(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        abort(404)
    analysis = analyze_incident(incident)
    return render_template("incident_details.html", incident=incident, analysis=analysis)



@after_bp.post("/api/evidence/preview")
def preview_evidence():
    """Extract text from user-selected evidence before incident creation; files are not retained."""
    files = [f for f in request.files.getlist("files") if f and f.filename]
    if not files:
        return jsonify({"error": "Choose at least one screenshot, image, PDF, text file or video."}), 400
    if len(files) > 8:
        return jsonify({"error": "Choose at most 8 files at a time."}), 400
    extracted, errors = [], []
    try:
        for uploaded in files:
            raw = uploaded.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
            if len(raw) > current_app.config["MAX_CONTENT_LENGTH"]:
                raise ValueError("A file exceeds the configured upload limit.")
            safe_name, ext = validate_file(uploaded.filename, raw, current_app.config["ALLOWED_EVIDENCE_EXTENSIONS"])
            suffix = "." + ext
            temp_path = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp:
                    temp.write(raw)
                    temp_path = temp.name
                result = extract_evidence_text(temp_path, ext)
                if result["text"].strip():
                    extracted.append(f"--- {safe_name} ---\n{result['text']}")
                if result.get("error"):
                    errors.append(f"{safe_name}: {result['error']}")
            finally:
                if temp_path and os.path.exists(temp_path):
                    os.unlink(temp_path)
        combined = "\n\n".join(extracted)[:50000]
        from modules.identifier_extractor import extract_identifiers
        ids = extract_identifiers(combined)
        dates = ids.get("dates", [])
        amounts = ids.get("amounts", [])
        # Prefill only unambiguous, parseable values. User must review all fields.
        first_amount = amounts[0].replace(",", "") if amounts else ""
        return jsonify({
            "message": "Evidence preview complete. Review every suggested value before saving.",
            "text": combined,
            "suggestions": {
                "description": combined[:12000],
                "suspected_upi": (ids.get("upi") or [""])[0],
                "suspected_phone": (ids.get("phone") or [""])[0].replace("+91", ""),
                "suspected_url": (ids.get("url") or [""])[0],
                "transaction_reference": (ids.get("transaction_ref") or [""])[0],
                "amount": first_amount,
                "incident_date": "",
                "transaction_date": "",
            },
            "extracted": {"upi": ids.get("upi", []), "phone": ids.get("phone", []), "url": ids.get("url", []), "transaction_ref": ids.get("transaction_ref", []), "dates": dates, "amounts": amounts},
            "files_processed": len(files), "warnings": errors,
            "privacy": "Preview files are processed temporarily and deleted after extraction; upload them again to attach them to a saved incident."
        })
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Evidence preview failed")
        return jsonify({"error": "Could not extract this evidence. Try a supported image, PDF or video."}), 500

@after_bp.post("/api/incidents/<int:incident_id>/evidence")
def upload_evidence(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        return jsonify({"error": "Incident not found."}), 404
    files = [f for f in request.files.getlist("files") if f and f.filename]
    if not files:
        return jsonify({"error": "Choose at least one evidence file."}), 400
    if len(files) > current_app.config["MAX_EVIDENCE_FILES"]:
        return jsonify({"error": f"Upload at most {current_app.config['MAX_EVIDENCE_FILES']} files at a time."}), 400
    results = []
    pending = []
    try:
        for uploaded in files:
            data = uploaded.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
            if len(data) > current_app.config["MAX_CONTENT_LENGTH"]:
                raise ValueError("An evidence file exceeds the maximum upload size.")
            safe_name, ext = validate_file(uploaded.filename, data, current_app.config["ALLOWED_EVIDENCE_EXTENSIONS"])
            stored_name, path = store_bytes(current_app.config["UPLOAD_FOLDER"], incident_id, safe_name, data, ext)
            pending.append(Path(path))
            extraction = extract_evidence_text(path, ext)
            evidence = Evidence(
                incident_id=incident_id, original_filename=safe_name, stored_filename=stored_name,
                file_type=ext, file_path=path, extracted_text=extraction["text"],
                processing_status=extraction["status"], processing_error=extraction["error"],
                ocr_confidence=extraction["confidence"],
            )
            evidence.digest = EvidenceDigest(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
            db.session.add(evidence)
            db.session.flush()
            if extraction["text"].strip():
                persist_extracted_identifiers(incident_id, evidence.id, extraction["text"])
            identifier_map = extract_identifiers(extraction["text"]) if extraction["text"] else {}
            identifier_count = sum(len(values) for key, values in identifier_map.items() if key not in {"dates", "amounts"})
            results.append({"id": evidence.id, "filename": safe_name, "status": extraction["status"], "extracted_identifier_count": identifier_count, "error": extraction["error"]})
        db.session.add(AuditLog(action="evidence_uploaded", entity_type="incident", entity_id=str(incident_id)))
        db.session.commit()
        pending.clear()
        return jsonify({"message": "Evidence upload processed.", "files": results}), 201
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Evidence processing failed")
        return jsonify({"error": "Evidence could not be processed. Try a smaller or different supported file."}), 500


    finally:
        for path in pending:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                current_app.logger.warning("Could not clean up incomplete upload")


@after_bp.get("/api/incidents/<int:incident_id>/integrity")
def integrity(incident_id):
    incident = db.get_or_404(Incident, incident_id)
    rows = []
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    for item in incident.evidence:
        expected = item.digest.sha256 if item.digest else None
        actual = None
        try:
            path = Path(item.file_path).resolve()
            if not path.is_relative_to(root):
                raise OSError("Outside storage")
            with path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            state = "Unverified" if not expected else ("Unchanged" if actual == expected else "Changed")
        except FileNotFoundError:
            state = "Missing"
        except OSError:
            state = "Unreadable"
        rows.append(dict(id=item.id, filename=item.original_filename, status=state,
                         upload_sha256=expected, current_sha256=actual,
                         upload_bytes=item.digest.size_bytes if item.digest else None))
    response = jsonify(incident_id=incident.id, files=rows)
    if request.args.get("download") == "1":
        response.headers["Content-Disposition"] = f'attachment; filename="incident-{incident_id}-integrity.json"'
    return response


@after_bp.post("/api/incidents/<int:incident_id>/analyze")
def analyze_incident_api(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        return jsonify({"error": "Incident not found."}), 404
    analysis = analyze_incident(incident)
    incident.status = "Analysed"
    db.session.add(AuditLog(action="incident_analysed", entity_type="incident", entity_id=str(incident_id)))
    db.session.commit()
    return jsonify({
        "incident_id": incident_id, "identifiers": analysis["identifiers"],
        "matches": analysis["matches"], "timeline": analysis["timeline"],
        "missing_evidence": analysis["missing_evidence"], "message_reviews": analysis["message_reviews"],
        "evidence_extractions": analysis["evidence_extractions"],
    })


@after_bp.get("/api/incidents/<int:incident_id>/report")
def incident_report(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        abort(404)
    pdf = generate_complaint_pdf(incident)
    db.session.add(AuditLog(action="report_generated", entity_type="incident", entity_id=str(incident_id)))
    db.session.commit()
    return send_file(pdf, mimetype="application/pdf", as_attachment=True, download_name=f"TRUSTNET_AI_Incident_{incident_id}_Report.pdf")


@after_bp.delete("/api/incidents/<int:incident_id>")
def delete_incident(incident_id):
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        return jsonify({"error": "Incident not found."}), 404
    paths = [Path(e.file_path) for e in incident.evidence]
    db.session.add(AuditLog(action="incident_deleted", entity_type="incident", entity_id=str(incident_id)))
    # Explicitly remove match and relationship rows for reliable SQLite cascade behaviour.
    from database.models import HistoricalMatch, Relationship
    HistoricalMatch.query.filter((HistoricalMatch.incident_id == incident_id) | (HistoricalMatch.matched_incident_id == incident_id)).delete(synchronize_session=False)
    Relationship.query.filter((Relationship.source_incident_id == incident_id) | (Relationship.target_incident_id == incident_id)).delete(synchronize_session=False)
    db.session.delete(incident)
    db.session.flush()
    from database.models import Identifier, IncidentIdentifier
    orphaned = Identifier.query.filter(~Identifier.id.in_(db.session.query(IncidentIdentifier.identifier_id))).all()
    for identifier in orphaned:
        db.session.delete(identifier)
    db.session.commit()
    for path in paths:
        try:
            if path.exists():
                path.unlink()
            if path.parent.exists() and not any(path.parent.iterdir()):
                path.parent.rmdir()
        except OSError:
            current_app.logger.warning("Could not remove an evidence file after incident deletion")
    return jsonify({"message": "Incident and its associated evidence records were deleted."})


@after_bp.post("/api/case-guide")
def case_guide():
    from modules.case_guide import classify, guide, EXAMPLES
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or any(not isinstance(data.get(k, ""), str)
            for k in ("topic", "question", "category", "description")):
        return jsonify(error="Invalid guide request."), 400
    question = data.get("question", "").strip()
    if len(question) > 300:
        return jsonify(error="Please use a shorter question."), 400
    topic = classify(question) if question else data.get("topic", "case")
    if topic not in EXAMPLES and topic != "unknown":
        return jsonify(error="Choose a listed topic."), 400
    record = analysis = None
    if "incident_id" in data:
        if type(data["incident_id"]) is not int or not 0 < data["incident_id"] < 2**63:
            return jsonify(error="Invalid record."), 400
        record = db.get_or_404(Incident, data["incident_id"])
        analysis = analyze_incident(record)
    response = jsonify(topic=topic, paragraphs=guide(topic, data, record, analysis))
    response.headers["Cache-Control"] = "no-store"
    return response
