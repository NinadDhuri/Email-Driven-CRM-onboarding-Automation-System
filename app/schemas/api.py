import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.entities import DocumentStatus, NotificationStatus, PriorityLevel, TicketStatus


class AttachmentIn(BaseModel):
    filename: str
    content_type: str
    content_base64: str


class EmailInboundRequest(BaseModel):
    message_id: str | None = None
    in_reply_to: str | None = None
    references: list[str] = Field(default_factory=list)
    subject: str | None = None
    from_name: str | None = None
    from_email: EmailStr
    body: str
    attachments: list[AttachmentIn] = Field(default_factory=list)


class EmailInboundResponse(BaseModel):
    ticket_id: uuid.UUID
    status: TicketStatus
    message: str
    duplicate: bool = False


class DocumentOut(BaseModel):
    id: uuid.UUID
    document_type: str | None
    original_filename: str
    content_type: str
    file_size: int
    sha256: str
    document_number: str | None
    status: DocumentStatus
    metadata_json: dict
    extracted_data: dict
    created_at: datetime

    class Config:
        from_attributes = True


class TimelineEventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    description: str
    payload: dict
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationOut(BaseModel):
    id: uuid.UUID
    recipient: str
    channel: str
    template_key: str
    status: NotificationStatus
    payload: dict
    created_at: datetime
    sent_at: datetime | None

    class Config:
        from_attributes = True


class TicketOut(BaseModel):
    id: uuid.UUID
    subject: str | None
    requester_name: str | None
    requester_email: str
    requester_phone: str | None
    requester_address: str | None
    requester_dob: date | None
    requester_age: int | None
    status: TicketStatus
    priority: PriorityLevel
    assigned_agent_id: uuid.UUID | None
    duplicate_of_ticket_id: uuid.UUID | None
    raw_email_hash: str
    message_id: str | None
    sla_due_at: datetime
    sla_breached: bool
    last_error: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TicketListResponse(BaseModel):
    items: list[TicketOut]
    total: int


class TicketStatusPatch(BaseModel):
    status: TicketStatus
