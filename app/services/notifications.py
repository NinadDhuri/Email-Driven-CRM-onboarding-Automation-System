from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.entities import Notification, NotificationStatus, Ticket
from app.services.timeline import add_log, add_timeline


def queue_notification(db: Session, ticket: Ticket, template_key: str, payload: dict | None = None) -> Notification:
    notification = Notification(
        ticket_id=ticket.id,
        recipient=ticket.requester_email,
        template_key=template_key,
        payload=payload or {},
    )
    db.add(notification)
    add_timeline(db, ticket, "notification_queued", f"Notification queued: {template_key}", {"template_key": template_key})
    return notification


def send_notification(db: Session, notification: Notification) -> None:
    notification.status = NotificationStatus.sent
    notification.sent_at = datetime.now(timezone.utc)
    add_log(db, notification.ticket, "notification", f"Notification sent: {notification.template_key}")
    add_timeline(
        db,
        notification.ticket,
        "notification_sent",
        f"Notification sent: {notification.template_key}",
        {"notification_id": str(notification.id)},
    )
