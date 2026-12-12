import re
from .identifier_extractor import extract_identifiers

RULES = [
    ("Urgent or pressured action", re.compile(r"\b(urgent|immediately|act now|within \d+ minutes|account will be blocked|last warning)\b", re.I), 12),
    ("OTP, PIN, password or credential request", re.compile(r"\b(share|send|tell|enter|confirm).{0,35}\b(otp|pin|password|cvv|passcode)\b|\b(otp|pin|password|cvv).{0,35}\b(share|send|tell)\b", re.I), 22),
    ("Threatening or account-suspension language", re.compile(r"\b(police case|legal action|account blocked|account suspended|arrest|freeze your account)\b", re.I), 14),
    ("Prize, refund or reward bait", re.compile(r"\b(won a prize|claim reward|cashback pending|refund approved|lottery|lucky winner)\b", re.I), 12),
    ("Payment or collect-request instruction", re.compile(r"\b(approve collect|collect request|scan and pay|pay now|send money|transfer immediately)\b", re.I), 10),
    ("Impersonation wording", re.compile(r"\b(customer care|bank officer|support team|official representative|rbi officer)\b", re.I), 7),
]


def analyze_message(message: str) -> dict:
    message = (message or "").strip()
    if not message:
        raise ValueError("Enter message text to analyse.")
    if len(message) > 12000:
        raise ValueError("Message is too long (maximum 12,000 characters).")
    indicators = []
    for label, pattern, points in RULES:
        matches = sorted({m.group(0) for m in pattern.finditer(message)})
        if matches:
            indicators.append({"label": label, "points": points, "phrases": matches[:5]})
    extracted = extract_identifiers(message)
    if extracted["url"]:
        indicators.append({"label": "Message contains one or more website links", "points": 8, "phrases": extracted["url"][:5]})
    score = min(100, sum(i["points"] for i in indicators))
    from .risk_analyzer import risk_band
    return {
        "score": score,
        "risk_level": risk_band(score),
        "indicators": indicators,
        "extracted_identifiers": extracted,
        "explanation": "Rules flag wording patterns for review; they do not prove that a sender or message is fraudulent.",
    }
