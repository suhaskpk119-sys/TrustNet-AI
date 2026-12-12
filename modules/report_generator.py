from datetime import datetime
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from xml.sax.saxutils import escape
from .incident_analyzer import analyze_incident


def _safe(value):
    text = str(value if value not in (None, "") else "Not supplied").replace("₹", "INR ")
    # ReportLab's built-in Helvetica font uses WinAnsi; replace unsupported glyphs safely.
    text = text.encode("cp1252", "replace").decode("cp1252")
    text = "".join(ch for ch in text if ch in "\n\r\t" or ord(ch) >= 32)
    return escape(text).replace("\n", "<br/>")


def generate_complaint_pdf(incident):
    analysis = analyze_incident(incident)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], alignment=TA_CENTER, textColor=colors.HexColor("#123c5a"), fontSize=18, leading=22))
    styles.add(ParagraphStyle(name="SmallNote", parent=styles["BodyText"], fontSize=8, leading=10, textColor=colors.HexColor("#555555")))
    styles.add(ParagraphStyle(name="TableCell", parent=styles["BodyText"], fontSize=7, leading=9, spaceAfter=0, spaceBefore=0))
    styles.add(ParagraphStyle(name="TableHeader", parent=styles["TableCell"], fontName="Helvetica-Bold", textColor=colors.white))
    cell = lambda value, header=False: Paragraph(_safe(value), styles["TableHeader"] if header else styles["TableCell"])
    story = [Paragraph("TRUSTNET AI", styles["ReportTitle"]), Paragraph("Complaint Assistance Report – For User Review", styles["Heading2"]), Spacer(1, 6*mm)]
    story.append(Paragraph(f"Generated: {_safe(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))}", styles["BodyText"]))
    story.append(Paragraph(f"Incident ID: {_safe(incident.id)}", styles["BodyText"]))
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph("1. Incident summary", styles["Heading2"]))
    summary = [
        [cell("Title"), cell(incident.title)], [cell("Category"), cell(incident.category)],
        [cell("Incident date"), cell(incident.incident_date)], [cell("Transaction date"), cell(incident.transaction_date)],
        [cell("Amount"), cell(f"INR {incident.amount:,.2f}" if incident.amount is not None else None)],
        [cell("Payment method"), cell(incident.payment_method)], [cell("Bank/provider"), cell(incident.bank_provider)],
        [cell("Transaction reference"), cell(incident.transaction_reference)], [cell("Status"), cell(incident.status)],
    ]
    table = Table(summary, colWidths=[43*mm, 125*mm], repeatRows=0)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (0,-1), colors.HexColor("#eaf1f5")), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"), ("PADDING", (0,0), (-1,-1), 6)]))
    story.extend([table, Spacer(1, 4*mm), Paragraph("2. User-provided description", styles["Heading2"]), Paragraph(_safe(incident.description), styles["BodyText"])])
    story.append(Paragraph("3. Extracted identifiers", styles["Heading2"]))
    rows = [[cell("Type", True), cell("Identifier", True), cell("Source", True), cell("Verification", True)]]
    for item in analysis["identifiers"]:
        rows.append([cell(item["type"]), cell(item["value"]), cell(item["source"]), cell(item["verification_status"])])
    if len(rows) == 1:
        rows.append([cell("—"), cell("No identifiers extracted/reported"), cell("—"), cell("—")])
    id_table = Table(rows, colWidths=[28*mm, 68*mm, 37*mm, 35*mm], repeatRows=1)
    id_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123c5a")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("FONTSIZE", (0,0), (-1,-1), 8), ("PADDING", (0,0), (-1,-1), 5)]))
    story.extend([id_table, Spacer(1, 4*mm), Paragraph("4. Evidence index and extraction", styles["Heading2"])])
    ev_rows = [[cell("File", True), cell("Type", True), cell("Uploaded", True), cell("Status", True), cell("OCR confidence", True)]]
    for ev in incident.evidence:
        ev_rows.append([cell(ev.original_filename), cell(ev.file_type), cell(ev.uploaded_at), cell(ev.processing_status), cell(f"{ev.ocr_confidence:.1f}%" if ev.ocr_confidence is not None else "Unavailable")])
    if len(ev_rows) == 1:
        ev_rows.append([cell("No evidence uploaded"), cell("—"), cell("—"), cell("—"), cell("—")])
    ev_table = Table(ev_rows, colWidths=[48*mm, 18*mm, 42*mm, 35*mm, 25*mm], repeatRows=1)
    ev_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123c5a")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("FONTSIZE", (0,0), (-1,-1), 7), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
    story.append(ev_table)
    if analysis.get("evidence_extractions"):
        story.append(Spacer(1, 3*mm))
        story.append(Paragraph("Extracted date and monetary strings (unverified)", styles["Heading3"]))
        extracted_rows = [[cell("Evidence" , True), cell("Dates mentioned", True), cell("Amount strings", True)]]
        for item in analysis["evidence_extractions"]:
            extracted_rows.append([cell(item["filename"]), cell(", ".join(item["dates"]) or "—"), cell(", ".join(item["amounts"]) or "—")])
        extracted_table = Table(extracted_rows, colWidths=[60*mm, 54*mm, 54*mm], repeatRows=1)
        extracted_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123c5a")), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
        story.append(extracted_table)
    for ev in incident.evidence:
        if ev.extracted_text:
            story.extend([Spacer(1, 2*mm), Paragraph(f"<b>{_safe(ev.original_filename)} – extracted text</b>", styles["BodyText"]), Paragraph(_safe(ev.extracted_text[:2500]), styles["SmallNote"])])
    story.append(Paragraph("5. Incident timeline", styles["Heading2"]))
    tl_rows = [[cell("When", True), cell("Event", True), cell("Source", True)]]
    for item in analysis["timeline"]:
        tl_rows.append([cell(item["when"]), cell(item["event"]), cell(item["source"])])
    if len(tl_rows) == 1:
        tl_rows.append([cell("—"), cell("No dated events available"), cell("—")])
    tl_table = Table(tl_rows, colWidths=[40*mm, 73*mm, 55*mm], repeatRows=1)
    tl_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123c5a")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("FONTSIZE", (0,0), (-1,-1), 7), ("VALIGN", (0,0), (-1,-1), "TOP"), ("PADDING", (0,0), (-1,-1), 4)]))
    story.extend([tl_table, Paragraph("6. Historical matching results", styles["Heading2"])])
    if analysis["matches"]:
        match_rows = [[cell("Identifier", True), cell("Related incident", True), cell("Title", True)]]
        for item in analysis["matches"]:
            match_rows.append([cell(item["identifier"]), cell(item["matched_incident_id"]), cell(item["matched_title"])])
        mt = Table(match_rows, colWidths=[65*mm, 25*mm, 78*mm], repeatRows=1)
        mt.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#123c5a")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#cbd5dc")), ("FONTSIZE", (0,0), (-1,-1), 7), ("PADDING", (0,0), (-1,-1), 4)]))
        story.append(mt)
    else:
        story.append(Paragraph("No shared identifiers matched other incidents in this database.", styles["BodyText"]))
    story.append(Paragraph("7. Missing or pending evidence", styles["Heading2"]))
    story.append(Paragraph(_safe(", ".join(analysis["missing_evidence"]) if analysis["missing_evidence"] else "No automatic missing-evidence flags."), styles["BodyText"]))
    story.append(Paragraph("8. Limitations and disclaimers", styles["Heading2"]))
    story.append(Paragraph("This document is a user-prepared assistance summary, not an official police complaint, FIR, government acknowledgement, or finding of wrongdoing. Extracted text and shared identifiers may be incomplete or inaccurate and have not been independently verified. A shared identifier is not proof of identity, coordination, or guilt. Review all entries and attach original evidence when contacting the appropriate institution.", styles["SmallNote"]))
    def add_page(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(18*mm, 10*mm, "TRUSTNET AI • For user review only")
        canvas.drawRightString(A4[0] - 18*mm, 10*mm, f"Page {document.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=add_page, onLaterPages=add_page)
    buffer.seek(0)
    return buffer
