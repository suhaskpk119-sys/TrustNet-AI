import csv
import io
import os
from pathlib import Path


def _ocr_image(image):
    try:
        import pytesseract
        from PIL import Image
        from flask import current_app
        configured = current_app.config.get("TESSERACT_CMD") or os.getenv("TESSERACT_CMD")
        if configured:
            pytesseract.pytesseract.tesseract_cmd = configured
        text = pytesseract.image_to_string(image)
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        confidences = [float(v) for v in data.get("conf", []) if str(v).replace(".", "", 1).isdigit() and float(v) >= 0]
        confidence = sum(confidences) / len(confidences) if confidences else None
        return text, confidence, None
    except Exception as exc:
        return "", None, f"OCR unavailable or failed: {type(exc).__name__}. Install Tesseract and configure TESSERACT_CMD."


def extract_evidence_text(path: str, file_type: str) -> dict:
    ext = file_type.lower().lstrip(".")
    if ext in {"txt", "csv"}:
        try:
            text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
            return {"text": text[:200000], "status": "Text extracted", "confidence": None, "error": None}
        except OSError as exc:
            return {"text": "", "status": "Processing failed", "confidence": None, "error": str(exc)}
    if ext in {"png", "jpg", "jpeg"}:
        try:
            from PIL import Image
            image = Image.open(path).convert("RGB")
            text, confidence, error = _ocr_image(image)
            status = "OCR completed" if text.strip() else ("OCR unavailable" if error else "No text found")
            return {"text": text[:200000], "status": status, "confidence": confidence, "error": error}
        except Exception as exc:
            return {"text": "", "status": "Processing failed", "confidence": None, "error": f"Image processing failed: {type(exc).__name__}."}
    if ext in {"mp4", "mov", "avi", "webm"}:
        # Sample up to 12 frames across the clip; no audio is recorded or transcribed.
        capture = None
        try:
            import cv2
            from PIL import Image
            capture = cv2.VideoCapture(path)
            if not capture.isOpened():
                raise ValueError("Video could not be opened by OpenCV.")
            total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
            if total <= 0:
                raise ValueError("Video contains no readable frames.")
            indexes = sorted(set(int(i * max(total - 1, 0) / 11) for i in range(min(12, total))))
            collected, errors = [], []
            for index in indexes:
                capture.set(cv2.CAP_PROP_POS_FRAMES, index)
                ok, frame = capture.read()
                if not ok:
                    continue
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                text, _, error = _ocr_image(Image.fromarray(frame))
                if text.strip():
                    collected.append(f"[Video frame {index}]")
                    collected.append(text)
                if error:
                    errors.append(error)
            combined = "\n".join(collected)[:200000]
            status = "Video frames analysed" if combined.strip() else ("OCR unavailable" if errors else "No readable text in sampled frames")
            return {"text": combined, "status": status, "confidence": None, "error": "; ".join(sorted(set(errors)))[:500] or None}
        except Exception as exc:
            return {"text": "", "status": "Video processing failed", "confidence": None, "error": f"Video processing unavailable: {type(exc).__name__}. Install compatible OpenCV codecs."}
        finally:
            if capture is not None:
                capture.release()
    if ext == "pdf":
        collected = []
        errors = []
        confidence_values = []
        try:
            import fitz
            document = fitz.open(path)
            for page in document:
                page_text = page.get_text("text")
                if page_text.strip():
                    collected.append(page_text)
                else:
                    # Scanned-page OCR is attempted only when Tesseract is available.
                    pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
                    from PIL import Image
                    image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                    text, confidence, error = _ocr_image(image)
                    if text.strip():
                        collected.append(text)
                    if confidence is not None:
                        confidence_values.append(confidence)
                    if error:
                        errors.append(error)
            document.close()
            combined = "\n".join(collected)[:200000]
            status = "Text extracted" if combined.strip() else ("OCR unavailable" if errors else "No text found")
            return {"text": combined, "status": status, "confidence": sum(confidence_values) / len(confidence_values) if confidence_values else None, "error": "; ".join(sorted(set(errors)))[:500] or None}
        except ImportError:
            try:
                from pypdf import PdfReader
                reader = PdfReader(path)
                combined = "\n".join(page.extract_text() or "" for page in reader.pages)[:200000]
                return {"text": combined, "status": "Text extracted" if combined.strip() else "No embedded text found", "confidence": None, "error": "Scanned-page OCR requires PyMuPDF and Tesseract." if not combined.strip() else None}
            except Exception as exc:
                return {"text": "", "status": "Processing failed", "confidence": None, "error": f"PDF extraction failed: {type(exc).__name__}."}
        except Exception as exc:
            return {"text": "", "status": "Processing failed", "confidence": None, "error": f"PDF extraction failed: {type(exc).__name__}."}
    return {"text": "", "status": "Unsupported", "confidence": None, "error": "Unsupported evidence type."}
