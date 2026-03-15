import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.entities import Document, EmailMessage, Ticket, TicketStatus
from app.schemas.api import EmailInboundRequest
from app.services.common import infer_document_type, parse_email_body, sha256_hex
from app.services.metrics import EMAILS_PROCESSED, TICKETS_CREATED
from app.services.notifications import queue_notification
from app.services.storage import decode_attachment, persist_attachment, validate_attachment
from app.services.timeline import add_log, add_timeline


def resolve_thread_ticket(db: Session, payload: EmailInboundRequest) -> Ticket | None:
    if payload.in_reply_to:
        email = db.execute(select(EmailMessage).where(EmailMessage.message_id == payload.in_reply_to)).scalars().first()
        if email:
            return email.ticket
    if payload.references:
        email = db.execute(select(EmailMessage).where(EmailMessage.message_id.in_(payload.references))).scalars().first()
        if email:
            return email.ticket
    return None


def ingest_email(db: Session, payload: EmailInboundRequest) -> tuple[Ticket, bool]:
    raw_payload = payload.model_dump()
    raw_hash = sha256_hex(str(raw_payload).encode("utf-8"))
    body_hash = sha256_hex(payload.body.encode("utf-8"))

    existing = db.execute(
        select(Ticket).options(selectinload(Ticket.documents), selectinload(Ticket.notifications)).where(
            or_(Ticket.raw_email_hash == raw_hash, Ticket.message_id == payload.message_id)
        )
    ).scalars().first()
    if existing:
        add_timeline(db, existing, "email_received", "Duplicate email ingestion ignored", {"message_id": payload.message_id})
        add_log(db, existing, "ingestion", "Duplicate request resolved through idempotency key")
        db.commit()
        return existing, True

    parsed = parse_email_body(payload.body)
    thread_ticket = resolve_thread_ticket(db, payload)
    if thread_ticket:
        ticket = thread_ticket
        add_timeline(db, ticket, "email_thread_matched", "Inbound reply mapped to existing ticket", {"message_id": payload.message_id})
    else:
        requested_age = int(parsed["age"]) if parsed.get("age", "").isdigit() else None
        requested_dob = None
        if parsed.get("dob"):
            try:
                requested_dob = date.fromisoformat(parsed["dob"])
            except ValueError:
                requested_dob = None
        ticket = Ticket(
            subject=payload.subject,
            requester_name=parsed.get("name") or payload.from_name,
            requester_email=payload.from_email,
            requester_phone=parsed.get("phone"),
            requester_address=parsed.get("address"),
            requester_dob=requested_dob,
            requester_age=requested_age,
            status=TicketStatus.received,
            raw_email_hash=raw_hash,
            message_id=payload.message_id,
            thread_key=payload.in_reply_to or payload.message_id or str(uuid.uuid4()),
            sla_due_at=datetime.now(timezone.utc) + timedelta(hours=get_settings().sla_hours),
        )
        db.add(ticket)
        db.flush()
        add_timeline(db, ticket, "ticket_created", "Ticket created from inbound email")
        add_log(db, ticket, "ingestion", "Inbound email accepted")
        TICKETS_CREATED.inc()

    email_message = EmailMessage(
        ticket_id=ticket.id,
        message_id=payload.message_id,
        in_reply_to=payload.in_reply_to,
        references=",".join(payload.references),
        from_name=payload.from_name,
        from_email=payload.from_email,
        subject=payload.subject,
        body_text=payload.body,
        raw_payload=raw_payload,
        body_hash=body_hash,
    )
    db.add(email_message)
    add_timeline(db, ticket, "email_received", "Inbound email stored", {"message_id": payload.message_id})

    for attachment in payload.attachments:
        content = decode_attachment(attachment.content_base64)
        valid, reason = validate_attachment(attachment.filename, attachment.content_type, content)
        if not valid:
            add_timeline(db, ticket, "document_rejected", reason or "Attachment rejected")
            add_log(db, ticket, "document_validation", reason or "Attachment rejected", level="warning")
            continue
        digest, storage_path = persist_attachment(str(ticket.id), attachment.filename, content)
        existing_doc = db.execute(select(Document).where(Document.sha256 == digest)).scalars().first()
        if existing_doc:
            add_timeline(
                db,
                ticket,
                "document_deduplicated",
                "Document hash already exists",
                {"existing_document_id": str(existing_doc.id)},
            )
            continue
        db.add(
            Document(
                ticket_id=ticket.id,
                document_type=infer_document_type(attachment.filename),
                original_filename=attachment.filename,
                content_type=attachment.content_type,
                storage_path=storage_path,
                file_size=len(content),
                sha256=digest,
                metadata_json={"virus_scan": "pending"},
            )
        )
        add_timeline(db, ticket, "documents_uploaded", f"Stored attachment {attachment.filename}")

    queue_notification(db, ticket, "onboarding_request_received", {"ticket_id": str(ticket.id)})
    EMAILS_PROCESSED.inc()
    db.commit()
    db.refresh(ticket)
    return ticket, False
