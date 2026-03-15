from sqlalchemy.orm import Session

from app.models.entities import ProcessingLog, Ticket, TimelineEvent


def add_timeline(db: Session, ticket: Ticket, event_type: str, description: str, payload: dict | None = None) -> None:
    db.add(TimelineEvent(ticket_id=ticket.id, event_type=event_type, description=description, payload=payload or {}))


def add_log(db: Session, ticket: Ticket, stage: str, message: str, level: str = "info", metadata: dict | None = None) -> None:
    db.add(
        ProcessingLog(
            ticket_id=ticket.id,
            stage=stage,
            message=message,
            level=level,
            metadata_json=metadata or {},
        )
    )
