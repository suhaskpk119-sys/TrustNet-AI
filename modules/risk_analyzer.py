from datetime import datetime, timezone

BANDS = ((29, "Low"), (59, "Moderate"), (79, "High"), (100, "Very High"))


def risk_band(score: int) -> str:
    score = max(0, min(100, int(score)))
    for upper, name in BANDS:
        if score <= upper:
            return name
    return "Very High"


def assess_identifier(records, extra_indicators=None) -> dict:
    """Explainable prototype scoring; a single unverified complaint stays low."""
    extra_indicators = extra_indicators or []
    incident_ids = {r["incident_id"] for r in records}
    score = 0
    reasons = []
    count = len(incident_ids)
    if count:
        report_points = min(30, count * 9)
        score += report_points
        reasons.append(f"{count} distinct historical incident(s) reference this identifier (+{report_points}).")
        verified_incidents = {
            r["incident_id"] for r in records
            if str(r.get("verification_status", "")).lower() in {"verified", "corroborated"}
        }
        verified = len(verified_incidents)
        if verified:
            points = min(20, verified * 8)
            score += points
            reasons.append(f"{verified} distinct incident(s) carry a verified or corroborated status (+{points}).")
        unverified_only = all(str(r.get("verification_status", "")).lower() not in {"verified", "corroborated"} for r in records)
        if unverified_only and count == 1:
            reasons.append("The only available report is unverified; the score is deliberately kept low.")
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        dates = [r.get("created_at") for r in records if r.get("created_at")]
        if dates:
            newest = max(dates)
            if newest.tzinfo:
                newest = newest.replace(tzinfo=None)
            age_days = max(0, (now - newest).days)
            if age_days <= 30:
                score += 12
                reasons.append("At least one linked report is from the last 30 days (+12).")
            elif age_days <= 180:
                score += 7
                reasons.append("At least one linked report is from the last 6 months (+7).")
        if count >= 2:
            score += min(15, (count - 1) * 7)
            reasons.append("The identifier is repeated across separate incidents (+repeat-match factor).")
    else:
        reasons.append("No matching reports found in the available sources checked.")
    for item in extra_indicators:
        points = int(item.get("points", 0))
        if points > 0:
            score += points
            reasons.append(f"{item['label']} (+{points}).")
    score = max(0, min(100, score))
    return {
        "score": score,
        "risk_level": risk_band(score),
        "reasons": reasons,
        "matching_records": records,
        "limitations": [
            "This is a prototype rule-based score, not a statistically validated fraud probability.",
            "Historical complaints are allegations unless independently verified.",
            "No matching report does not guarantee that an identifier is safe.",
            "A phone number may have been reassigned; historical reports do not identify its current subscriber.",
        ],
    }


def assess_indicators(indicators, base_score=0):
    score = min(100, max(0, int(base_score) + sum(int(x.get("points", 0)) for x in indicators)))
    return {"score": score, "risk_level": risk_band(score), "reasons": [f"{x['label']} (+{x['points']})." for x in indicators]}
