from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.entities import Document, DocumentStatus, Ticket, TicketStatus
from app.services.common import calculate_age, normalize_string


def detect_priority(ticket: Ticket, documents: list[Document]) -> str:
    email_domain = ticket.requester_email.split("@")[-1].lower()
    if email_domain in {"vip.example.com", "founder.example.com"}:
        return "urgent"
    if len(documents) == 0:
        return "high"
    if ticket.duplicate_of_ticket_id:
        return "high"
    return "medium"


def duplicate_ticket_lookup(db: Session, ticket: Ticket, document_numbers: list[str]) -> Ticket | None:
    filters = [Ticket.id != ticket.id]
    clauses = [Ticket.requester_email == ticket.requester_email]
    if ticket.requester_phone:
        clauses.append(Ticket.requester_phone == ticket.requester_phone)
    candidate = db.execute(select(Ticket).where(*filters).where(or_(*clauses)).order_by(Ticket.created_at.desc())).scalars().first()
    if candidate:
        return candidate
    if document_numbers:
        return (
            db.execute(
                select(Ticket)
                .join(Document)
                .where(Ticket.id != ticket.id, Document.document_number.in_(document_numbers))
                .order_by(Ticket.created_at.desc())
            )
            .scalars()
            .first()
        )
    return None


def validate_ticket(ticket: Ticket, documents: list[Document]) -> tuple[TicketStatus, list[str]]:
    issues: list[str] = []
    if not documents:
        issues.append("Missing required identity documents")
        return TicketStatus.rejected, issues

    safe_documents = [doc for doc in documents if doc.status != DocumentStatus.quarantined]
    if not safe_documents:
        issues.append("All documents quarantined during security scan")
        return TicketStatus.rejected, issues

    extracted = [doc.extracted_data for doc in safe_documents if doc.extracted_data]
    document_numbers = [item.get("document_number") for item in extracted if item.get("document_number")]
    if not any(doc.document_type == "aadhaar" for doc in documents):
        issues.append("Aadhaar document missing")

    for item in extracted:
        name = normalize_string(item.get("name"))
        ticket_name = normalize_string(ticket.requester_name)
        if ticket_name and name and ticket_name != name:
            issues.append("Name mismatch between email and document")
        address = normalize_string(item.get("address"))
        ticket_address = normalize_string(ticket.requester_address)
        if ticket_address and address and ticket_address != address:
            issues.append("Address mismatch between email and Aadhaar")
        dob_value = item.get("dob")
        if dob_value:
            dob = date.fromisoformat(dob_value)
            age = calculate_age(dob)
            if ticket.requester_age is not None and ticket.requester_age != age:
                issues.append("Age mismatch from DOB")

    if len(set(document_numbers)) != len(document_numbers):
        issues.append("Duplicate identity document attached")

    if issues:
        if any("missing" in issue.lower() or "quarantined" in issue.lower() for issue in issues):
            return TicketStatus.rejected, issues
        return TicketStatus.requires_manual_review, issues
    return TicketStatus.approved, issues
