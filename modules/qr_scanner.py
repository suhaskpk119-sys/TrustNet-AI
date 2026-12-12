from urllib.parse import urlsplit, parse_qs


def parse_qr_payload(payload: str) -> dict:
    raw = (payload or "").strip()
    if not raw:
        return {"raw_payload": "", "is_upi": False, "fields": {}, "message": "The QR code did not contain readable text."}
    parsed = urlsplit(raw)
    scheme = parsed.scheme.lower()
    is_upi = scheme == "upi" and parsed.netloc.lower() == "pay"
    if not is_upi:
        return {"raw_payload": raw[:4000], "is_upi": False, "fields": {}, "message": "QR decoded, but it is not a supported UPI payment URI."}
    params = parse_qs(parsed.query, keep_blank_values=True)
    fields = {}
    for key, label in (("pa", "payee_upi_id"), ("pn", "payee_name"), ("am", "amount"), ("cu", "currency"), ("tn", "transaction_note")):
        values = params.get(key)
        if values and values[0] != "":
            fields[label] = values[0][:500]
    return {
        "raw_payload": raw[:4000],
        "is_upi": True,
        "fields": fields,
        "message": "UPI payment information was decoded. Decoding does not verify the recipient or payment request.",
    }


def decode_qr_image(file_bytes: bytes) -> str:
    try:
        import cv2
        import numpy as np
        image = cv2.imdecode(np.frombuffer(file_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("The uploaded image could not be opened.")
        detector = cv2.QRCodeDetector()
        text, points, _ = detector.detectAndDecode(image)
        if points is None or not text:
            raise ValueError("No readable QR code was detected in this image.")
        return text
    except ImportError as exc:
        raise RuntimeError("QR scanning requires opencv-python-headless. Install requirements.txt and try again.") from exc
