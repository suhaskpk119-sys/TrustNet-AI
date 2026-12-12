import ipaddress
from urllib.parse import urlsplit
from .identifier_extractor import normalize_url


def analyze_url(value: str) -> dict:
    normalized = normalize_url(value)
    parsed = urlsplit(normalized)
    host = parsed.hostname or ""
    indicators = []
    try:
        ipaddress.ip_address(host)
        indicators.append({"label": "The URL uses a raw IP address instead of a domain name", "points": 18})
    except ValueError:
        pass
    if parsed.username or parsed.password:
        indicators.append({"label": "The URL includes user-information before the host", "points": 22})
    if host.count(".") >= 4:
        indicators.append({"label": "The domain has an unusually deep subdomain structure", "points": 10})
    labels = host.split(".")
    brand_like_tokens = ("bank", "upi", "pay", "sbi", "hdfc", "icici", "axis", "support", "wallet")
    if len(labels) >= 3 and any(token in label for label in labels[:-2] for token in brand_like_tokens):
        indicators.append({"label": "A bank, payment or support-style term appears in a subdomain position", "points": 12})
    if "xn--" in host:
        indicators.append({"label": "The hostname contains an internationalised/punycode label", "points": 10})
    if len(host) > 55:
        indicators.append({"label": "The hostname is unusually long", "points": 8})
    if parsed.scheme == "http":
        indicators.append({"label": "The URL does not use HTTPS", "points": 8})
    suspicious_words = ("verify", "secure", "urgent", "login", "wallet", "refund", "kyc", "update")
    found = [word for word in suspicious_words if word in host.lower()]
    if found:
        indicators.append({"label": "The domain contains potentially misleading words: " + ", ".join(found), "points": 8})
    return {"normalized_url": normalized, "host": host, "indicators": indicators}
