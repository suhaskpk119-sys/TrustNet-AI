import re
from urllib.parse import urlsplit, urlunsplit

UPI_RE = re.compile(r"(?i)(?<![\w.-])[a-z0-9._-]{2,64}@[a-z0-9.-]{2,64}(?![\w.-])")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>'\"]+|\b[a-z0-9.-]+\.(?:com|in|net|org|info|co|io|biz|xyz|online|site)(?:/[^\s<>'\"]*)?")
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)|(?<!\d)0[6-9]\d{9}(?!\d)")
TXN_RE = re.compile(r"(?i)\b(?:utr|rrn|txn|transaction|ref(?:erence)?)[\s:#-]*([A-Z0-9]{8,24})\b")
DATE_RE = re.compile(r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
AMOUNT_RE = re.compile(r"(?i)(?:₹|rs\.?|inr)\s?([0-9,]+(?:\.\d{1,2})?)")


def normalize_upi(value: str) -> str:
    value = (value or "").strip().lower()
    if not UPI_RE.fullmatch(value):
        raise ValueError("Enter a valid UPI ID in the form name@handle.")
    return value


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("0091"):
        digits = digits[4:]
    elif digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise ValueError("Enter a valid 10-digit Indian mobile number.")
    return "+91" + digits


def normalize_transaction_reference(value: str) -> str:
    token = re.sub(r"[^A-Za-z0-9]", "", value or "").upper()
    if not 6 <= len(token) <= 32:
        raise ValueError("Transaction reference should contain 6 to 32 letters or digits.")
    return token


def normalize_url(value: str) -> str:
    raw = (value or "").strip()
    if not raw or len(raw) > 2048:
        raise ValueError("Enter a website URL (maximum 2048 characters).")
    candidate = raw if "://" in raw else "https://" + raw
    parsed = urlsplit(candidate)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid HTTP or HTTPS website URL.")
    try:
        host = parsed.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        port = f":{parsed.port}" if parsed.port else ""
    except (UnicodeError, ValueError):
        raise ValueError("The website URL contains an invalid host or port.")
    if not host or any(ch.isspace() for ch in host):
        raise ValueError("Enter a valid website host.")
    netloc = host + port
    path = parsed.path or "/"
    return urlunsplit((parsed.scheme.lower(), netloc, path, parsed.query, ""))


def extract_identifiers(text: str) -> dict:
    text = text or ""
    upis = sorted({m.group(0).lower() for m in UPI_RE.finditer(text)})
    emails = sorted({m.group(0).lower() for m in EMAIL_RE.finditer(text)})
    # Avoid treating the email address's local/host components as a separate UPI value.
    upis = [u for u in upis if u not in emails]
    phones = set()
    for match in PHONE_RE.finditer(text):
        try:
            phones.add(normalize_phone(match.group(0)))
        except ValueError:
            pass
    urls = set()
    for match in URL_RE.finditer(text):
        candidate = match.group(0).rstrip(".,);]}")
        try:
            urls.add(normalize_url(candidate))
        except ValueError:
            continue
    txn_refs = sorted({m.group(1).upper() for m in TXN_RE.finditer(text)})
    dates = sorted(set(DATE_RE.findall(text)))
    amounts = sorted(set(AMOUNT_RE.findall(text)))
    return {
        "upi": upis,
        "phone": sorted(phones),
        "url": sorted(urls),
        "email": emails,
        "transaction_ref": txn_refs,
        "dates": dates,
        "amounts": amounts,
    }
