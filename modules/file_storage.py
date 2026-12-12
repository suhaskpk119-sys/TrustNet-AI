from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename
from PIL import Image
import io


def validate_file(filename: str, data: bytes, allowed_extensions=None) -> tuple[str, str]:
    allowed_extensions = allowed_extensions or {"png", "jpg", "jpeg", "pdf", "txt", "csv", "mp4", "mov", "avi", "webm"}
    safe = secure_filename(filename or "")
    if not safe or "." not in safe:
        raise ValueError("Choose a file with a supported extension.")
    ext = safe.rsplit(".", 1)[1].lower()
    if ext not in allowed_extensions:
        raise ValueError(f"Unsupported file type: .{ext}. Allowed types: {', '.join(sorted(allowed_extensions))}.")
    if not data:
        raise ValueError("The uploaded file is empty.")
    if ext == "png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("The file content does not match a PNG image.")
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception as exc:
            raise ValueError("The PNG image is invalid or corrupted.") from exc
    elif ext in {"jpg", "jpeg"}:
        if not data.startswith(b"\xff\xd8\xff"):
            raise ValueError("The file content does not match a JPEG image.")
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception as exc:
            raise ValueError("The JPEG image is invalid or corrupted.") from exc
    elif ext == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("The file content does not match a PDF document.")
    elif ext in {"mp4", "mov"}:
        if b"ftyp" not in data[:32]:
            raise ValueError("The file content does not look like an MP4/MOV video.")
    elif ext == "avi":
        if not (data.startswith(b"RIFF") and data[8:12] == b"AVI "):
            raise ValueError("The file content does not match an AVI video.")
    elif ext == "webm":
        if not data.startswith(b"\x1a\x45\xdf\xa3"):
            raise ValueError("The file content does not match a WebM video.")
    elif ext in {"txt", "csv"}:
        sample = data[:4096]
        if b"\x00" in sample:
            raise ValueError("Text and CSV files must contain readable text, not binary data.")
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Text and CSV uploads must use UTF-8 encoding.") from exc
    return safe, ext


def store_bytes(root: str, incident_id: int, filename: str, data: bytes, ext: str) -> tuple[str, str]:
    directory = Path(root).resolve() / f"incident-{incident_id}"
    directory.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid4().hex}.{ext}"
    destination = (directory / stored).resolve()
    if directory not in destination.parents:
        raise ValueError("Invalid storage path.")
    destination.write_bytes(data)
    return stored, str(destination)
