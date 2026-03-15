from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.entities import Document, Ticket
from app.schemas.api import (
    DocumentOut,
    EmailInboundRequest,
    EmailInboundResponse,
    NotificationOut,
    TicketListResponse,
    TicketOut,
    TicketStatusPatch,
    TimelineEventOut,
)
from app.services.ingestion import ingest_email
from app.services.rate_limit import check_rate_limit
from app.services.timeline import add_log, add_timeline
from app.workers.tasks import process_ticket_task, send_notification_task


router = APIRouter()


@router.post("/email/inbound", response_model=EmailInboundResponse)
def inbound_email(payload: EmailInboundRequest, request: Request, db: Session = Depends(get_db)) -> EmailInboundResponse:
    check_rate_limit(request)
    ticket, duplicate = ingest_email(db, payload)
    if not duplicate:
        process_ticket_task.delay(str(ticket.id))
        for notification in ticket.notifications:
            send_notification_task.delay(str(notification.id))
    return EmailInboundResponse(
        ticket_id=ticket.id,
        status=ticket.status,
        message="Inbound email accepted",
        duplicate=duplicate,
    )


@router.get("/tickets", response_model=TicketListResponse)
def list_tickets(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    email: str | None = Query(default=None),
    phone: str | None = Query(default=None),
    document_number: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> TicketListResponse:
    query = select(Ticket).distinct().order_by(Ticket.created_at.desc())
    if document_number:
        query = query.join(Document)
    filters = []
    if q:
        wildcard = f"%{q}%"
        filters.append(
            or_(
                Ticket.requester_name.ilike(wildcard),
                Ticket.requester_email.ilike(wildcard),
                Ticket.requester_phone.ilike(wildcard),
            )
        )
    if status:
        filters.append(Ticket.status == status)
    if email:
        filters.append(Ticket.requester_email == email)
    if phone:
        filters.append(Ticket.requester_phone == phone)
    if document_number:
        filters.append(Document.document_number == document_number)
    if filters:
        query = query.where(*filters)
    items = db.execute(query).scalars().all()
    return TicketListResponse(items=items, total=len(items))


@router.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: str, db: Session = Depends(get_db)) -> TicketOut:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.patch("/tickets/{ticket_id}/status", response_model=TicketOut)
def update_ticket_status(ticket_id: str, payload: TicketStatusPatch, db: Session = Depends(get_db)) -> TicketOut:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ticket.status = payload.status
    add_timeline(db, ticket, "status_updated", f"Status updated to {payload.status.value}")
    add_log(db, ticket, "admin", f"Admin changed status to {payload.status.value}")
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/tickets/{ticket_id}/timeline", response_model=list[TimelineEventOut])
def ticket_timeline(ticket_id: str, db: Session = Depends(get_db)) -> list[TimelineEventOut]:
    ticket = db.execute(select(Ticket).options(selectinload(Ticket.timeline_events)).where(Ticket.id == ticket_id)).scalars().first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket.timeline_events


@router.get("/tickets/{ticket_id}/documents", response_model=list[DocumentOut])
def ticket_documents(ticket_id: str, db: Session = Depends(get_db)) -> list[DocumentOut]:
    ticket = db.execute(select(Ticket).options(selectinload(Ticket.documents)).where(Ticket.id == ticket_id)).scalars().first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket.documents


@router.get("/tickets/{ticket_id}/notifications", response_model=list[NotificationOut])
def ticket_notifications(ticket_id: str, db: Session = Depends(get_db)) -> list[NotificationOut]:
    ticket = db.execute(select(Ticket).options(selectinload(Ticket.notifications)).where(Ticket.id == ticket_id)).scalars().first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket.notifications


@router.post("/tickets/{ticket_id}/reprocess", response_model=TicketOut)
def reprocess_ticket(ticket_id: str, db: Session = Depends(get_db)) -> TicketOut:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    add_timeline(db, ticket, "reprocess_requested", "Admin requested ticket reprocessing")
    add_log(db, ticket, "admin", "Ticket queued for reprocessing")
    db.commit()
    process_ticket_task.delay(str(ticket.id))
    return ticket
