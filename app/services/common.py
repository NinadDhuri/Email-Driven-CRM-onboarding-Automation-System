import hashlib
import re
from datetime import date

from dateutil.relativedelta import relativedelta


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def infer_document_type(filename: str) -> str:
    lower = filename.lower()
    if "aadhaar" in lower or "aadhar" in lower:
        return "aadhaar"
    if "pan" in lower:
        return "pan"
    return "other_identity"


def parse_email_body(body: str) -> dict:
    patterns = {
        "name": r"(?im)^name\s*[:\-]\s*(.+)$",
        "email": r"(?im)^email\s*[:\-]\s*(.+)$",
        "phone": r"(?im)^phone\s*[:\-]\s*(.+)$",
        "address": r"(?im)^address\s*[:\-]\s*(.+)$",
        "dob": r"(?im)^dob\s*[:\-]\s*(.+)$",
        "age": r"(?im)^age\s*[:\-]\s*(.+)$",
    }
    data: dict[str, str] = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, body)
        if match:
            data[key] = match.group(1).strip()
    return data


def normalize_string(value: str | None) -> str | None:
    if value is None:
        return None
    return re.sub(r"\s+", " ", value.strip()).lower()


def calculate_age(dob: date) -> int:
    return relativedelta(date.today(), dob).years
