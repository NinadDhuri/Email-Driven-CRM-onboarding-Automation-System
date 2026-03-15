from datetime import datetime, timezone

from celery import Task
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import SessionLocal
from app.models.entities import DocumentStatus, Notification, Ticket, TicketStatus
from app.services.assignment import assign_agent
from app.services.document_parser import simulate_document_extraction
from app.services.metrics import PROCESSING_RETRIES, PROCESSING_TIME, VALIDATION_FAILURES
from app.services.notifications import queue_notification, send_notification
from app.services.timeline import add_log, add_timeline
from app.services.validation import detect_priority, duplicate_ticket_lookup, validate_ticket
from app.workers.celery_app import celery_app


class DatabaseTask(Task):
    _db_session: Session | None = None

    @property
    def db(self) -> Session:
        if self._db_session is None:
            self._db_session = SessionLocal()
        return self._db_session

    def after_return(self, *args, **kwargs) -> None:
        if self._db_session is not None:
            self._db_session.close()
            self._db_session = None


@celery_app.task(bind=True, base=DatabaseTask, max_retries=3, autoretry_for=(Exception,), retry_backoff=True)
def process_ticket_task(self, ticket_id: str) -> None:
    db = self.db
    started = datetime.now(timezone.utc)
    ticket = (
        db.execute(
            select(Ticket)
            .options(selectinload(Ticket.documents), selectinload(Ticket.notifications))
            .where(Ticket.id == ticket_id)
            .with_for_update(skip_locked=True)
        )
        .scalars()
        .first()
    )
    if not ticket:
        return
    if ticket.locked_at and ticket.status == TicketStatus.processing:
        return

    ticket.locked_at = datetime.now(timezone.utc)
    ticket.locked_by = self.request.id
    ticket.status = TicketStatus.processing
    add_timeline(db, ticket, "status_updated", "Ticket moved to processing")
    add_log(db, ticket, "processing", "Worker started pipeline execution")
    db.commit()

    try:
        for document in ticket.documents:
            document.status = DocumentStatus.scanning
            add_timeline(db, ticket, "security_scan_started", f"Security scan started for {document.original_filename}")
            document.status = DocumentStatus.quarantined if "virus" in document.original_filename.lower() else DocumentStatus.safe
            document.metadata_json = {**document.metadata_json, "virus_scan": document.status.value}
            add_timeline(db, ticket, "security_scan_completed", f"Security scan result: {document.status.value}")
            if document.status == DocumentStatus.safe:
                extracted = simulate_document_extraction(document.document_type or "other_identity", document.original_filename)
                document.extracted_data = extracted
                document.document_number = extracted.get("document_number")
                document.status = DocumentStatus.parsed
                add_timeline(db, ticket, "document_parsed", f"Parsed {document.original_filename}", extracted)

        duplicate = duplicate_ticket_lookup(
            db,
            ticket,
            [doc.document_number for doc in ticket.documents if doc.document_number],
        )
        if duplicate:
            ticket.duplicate_of_ticket_id = duplicate.id
            add_timeline(db, ticket, "duplicate_detected", "Duplicate submission detected", {"duplicate_ticket_id": str(duplicate.id)})

        ticket.priority = detect_priority(ticket, ticket.documents)
        ticket.status = TicketStatus.awaiting_validation
        add_timeline(db, ticket, "status_updated", "Ticket moved to awaiting_validation")
        status, issues = validate_ticket(ticket, ticket.documents)
        ticket.status = status

        agent = assign_agent(db)
        if agent:
            ticket.assigned_agent_id = agent.id
            add_timeline(db, ticket, "ticket_assigned", f"Assigned to {agent.email}")

        if issues:
            VALIDATION_FAILURES.inc()
            add_timeline(db, ticket, "validation_failed", "Validation issues detected", {"issues": issues})
            add_log(db, ticket, "validation", "; ".join(issues), level="warning")
        else:
            add_timeline(db, ticket, "validation_passed", "Validation checks passed")
            add_log(db, ticket, "validation", "Validation checks passed")

        new_notifications = []
        if ticket.status == TicketStatus.approved:
            new_notifications.append(queue_notification(db, ticket, "ticket_approved", {"ticket_id": str(ticket.id)}))
        elif ticket.status == TicketStatus.rejected:
            new_notifications.append(queue_notification(db, ticket, "ticket_rejected", {"ticket_id": str(ticket.id), "issues": issues}))
        elif ticket.status == TicketStatus.requires_manual_review:
            new_notifications.append(queue_notification(db, ticket, "documents_need_review", {"ticket_id": str(ticket.id), "issues": issues}))

        ticket.locked_at = None
        ticket.locked_by = None
        db.commit()
        for notification in new_notifications:
            send_notification_task.delay(str(notification.id))
    except Exception as exc:
        PROCESSING_RETRIES.inc()
        ticket.status = TicketStatus.failed
        ticket.last_error = str(exc)
        ticket.locked_at = None
        ticket.locked_by = None
        add_timeline(db, ticket, "status_updated", "Ticket moved to failed", {"error": str(exc)})
        add_log(db, ticket, "processing", str(exc), level="error")
        db.commit()
        raise
    finally:
        PROCESSING_TIME.observe((datetime.now(timezone.utc) - started).total_seconds())


@celery_app.task(bind=True, base=DatabaseTask)
def send_notification_task(self, notification_id: str) -> None:
    db = self.db
    notification = (
        db.execute(select(Notification).options(selectinload(Notification.ticket)).where(Notification.id == notification_id))
        .scalars()
        .first()
    )
    if not notification:
        return
    send_notification(db, notification)
    db.commit()


@celery_app.task(bind=True, base=DatabaseTask)
def monitor_sla_task(self) -> None:
    db = self.db
    candidates = (
        db.execute(
            select(Ticket).where(
                Ticket.sla_breached.is_(False),
                Ticket.status.in_(
                    [
                        TicketStatus.received,
                        TicketStatus.processing,
                        TicketStatus.awaiting_validation,
                        TicketStatus.requires_manual_review,
                    ]
                ),
                Ticket.sla_due_at < datetime.now(timezone.utc),
            )
        )
        .scalars()
        .all()
    )
    for ticket in candidates:
        ticket.sla_breached = True
        add_timeline(db, ticket, "sla_breached", "Ticket breached SLA threshold")
        notification = queue_notification(db, ticket, "sla_breached", {"ticket_id": str(ticket.id)})
        db.flush()
        send_notification_task.delay(str(notification.id))
    db.commit()
