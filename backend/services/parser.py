import csv
import hashlib
import io
import json
from pathlib import Path
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".json", ".csv"}


def compute_text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def infer_category(filename: str) -> str:
    lower = filename.lower()
    if "policy" in lower:
        return "Policy"
    if "faq" in lower:
        return "FAQ"
    if "incident" in lower or "runbook" in lower:
        return "Runbook"
    if "benefit" in lower or "expense" in lower:
        return "Benefits"
    if "deploy" in lower or "cicd" in lower:
        return "Deployment"
    if "guide" in lower or "onboard" in lower:
        return "Guide"
    return "General"


def infer_tags(filename: str) -> list:
    lower = filename.lower()
    tags = []
    keywords = [
        "policy",
        "security",
        "faq",
        "support",
        "onboarding",
        "guide",
        "incident",
        "runbook",
        "benefits",
        "expenses",
        "deployment",
    ]
    for word in keywords:
        if word in lower:
            tags.append(word)
    if not tags:
        tags.append("internal")
    return tags


def parse_file_bytes(filename: str, raw_bytes: bytes) -> str:
    if not raw_bytes or len(raw_bytes) == 0:
        raise ValueError("Uploaded file is empty.")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type '{ext}'. Allowed types: {allowed}")

    if ext in {".txt", ".md"}:
        if b"\x00" in raw_bytes:
            raise ValueError("File appears to be corrupted or binary.")
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("File is corrupted and cannot be decoded as UTF-8 text.")

    elif ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = []
            for page in reader.pages:
                extracted = page.extract_text() or ""
                if extracted.strip():
                    pages.append(extracted.strip())
            text = "\n\n".join(pages)
        except Exception:
            raise ValueError("PDF file is corrupted or unreadable.")

    elif ext == ".json":
        try:
            decoded = raw_bytes.decode("utf-8")
            parsed = json.loads(decoded)
            text = json.dumps(parsed, indent=2, ensure_ascii=False)
        except Exception:
            raise ValueError("JSON file is corrupted or invalid.")

    elif ext == ".csv":
        if b"\x00" in raw_bytes:
            raise ValueError("CSV file appears to be corrupted.")
        try:
            decoded = raw_bytes.decode("utf-8")
            reader = csv.reader(io.StringIO(decoded))
            lines = [" | ".join(row) for row in reader if any(cell.strip() for cell in row)]
            text = "\n".join(lines)
        except Exception:
            raise ValueError("CSV file is corrupted or unreadable.")

    cleaned = text.strip()
    if not cleaned:
        raise ValueError("No readable text could be extracted from the file.")
    return cleaned


def parse_file_path(file_path: Path) -> str:
    if not file_path.exists():
        raise ValueError(f"File not found: {file_path.name}")
    raw_bytes = file_path.read_bytes()
    return parse_file_bytes(file_path.name, raw_bytes)
