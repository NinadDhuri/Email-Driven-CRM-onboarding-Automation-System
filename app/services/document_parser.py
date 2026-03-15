import re
from datetime import datetime


def simulate_document_extraction(document_type: str, filename: str) -> dict:
    stem = filename.rsplit(".", 1)[0]
    name = stem.replace("_", " ").replace("-", " ").title()
    document_number_match = re.search(r"([A-Z0-9]{8,16})", filename.upper())
    document_number = document_number_match.group(1) if document_number_match else None
    payload = {
        "name": name if name else None,
        "document_number": document_number,
        "address": "Unknown",
        "dob": None,
        "document_type": document_type,
        "parsed_at": datetime.utcnow().isoformat(),
    }
    if document_type == "aadhaar":
        payload["dob"] = "1995-01-01"
        payload["address"] = "Demo Address From Aadhaar"
    elif document_type == "pan":
        payload["dob"] = "1995-01-01"
    return payload
