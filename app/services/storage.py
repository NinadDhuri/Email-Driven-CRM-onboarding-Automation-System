import base64
from pathlib import Path

from app.core.config import get_settings
from app.services.common import sha256_hex


ALLOWED_CONTENT_TYPES = {"application/pdf", "image/jpeg", "image/png"}
ALLOWED_SUFFIXES = {".pdf", ".jpg", ".jpeg", ".png"}


def decode_attachment(content_base64: str) -> bytes:
    return base64.b64decode(content_base64)


def validate_attachment(filename: str, content_type: str, content: bytes) -> tuple[bool, str | None]:
    settings = get_settings()
    suffix = Path(filename).suffix.lower()
    if content_type not in ALLOWED_CONTENT_TYPES or suffix not in ALLOWED_SUFFIXES:
        return False, "Unsupported document format"
    if len(content) > settings.max_attachment_size_mb * 1024 * 1024:
        return False, "Attachment exceeds configured size limit"
    return True, None


def persist_attachment(ticket_id: str, filename: str, content: bytes) -> tuple[str, str]:
    digest = sha256_hex(content)
    storage_root = get_settings().storage_path / ticket_id
    storage_root.mkdir(parents=True, exist_ok=True)
    target = storage_root / f"{digest}_{Path(filename).name}"
    target.write_bytes(content)
    return digest, str(target)
