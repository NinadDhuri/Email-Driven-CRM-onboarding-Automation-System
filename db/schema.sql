CREATE TABLE tickets (
    id UUID PRIMARY KEY,
    thread_key VARCHAR(255),
    subject VARCHAR(500),
    requester_name VARCHAR(255),
    requester_email VARCHAR(255) NOT NULL,
    requester_phone VARCHAR(50),
    requester_address TEXT,
    requester_dob DATE,
    requester_age INTEGER,
    status VARCHAR(64) NOT NULL,
    priority VARCHAR(32) NOT NULL,
    assigned_agent_id UUID,
    duplicate_of_ticket_id UUID,
    raw_email_hash VARCHAR(64) NOT NULL UNIQUE,
    message_id VARCHAR(255) UNIQUE,
    locked_at TIMESTAMPTZ,
    locked_by VARCHAR(255),
    sla_due_at TIMESTAMPTZ NOT NULL,
    sla_breached BOOLEAN NOT NULL DEFAULT FALSE,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE email_messages (
    id UUID PRIMARY KEY,
    ticket_id UUID NOT NULL REFERENCES tickets(id),
    message_id VARCHAR(255),
    in_reply_to VARCHAR(255),
    "references" TEXT,
    from_name VARCHAR(255),
    from_email VARCHAR(255) NOT NULL,
    subject VARCHAR(500),
    body_text TEXT,
    raw_payload JSONB NOT NULL,
    body_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_email_messages_message_id UNIQUE (message_id)
);

CREATE TABLE agents (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE documents (
    id UUID PRIMARY KEY,
    ticket_id UUID NOT NULL REFERENCES tickets(id),
    document_type VARCHAR(100),
    original_filename VARCHAR(255) NOT NULL,
    content_type VARCHAR(100) NOT NULL,
    storage_path TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    document_number VARCHAR(100),
    status VARCHAR(64) NOT NULL,
    metadata_json JSONB NOT NULL,
    extracted_data JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_documents_sha256 UNIQUE (sha256)
);

CREATE TABLE timeline_events (
    id UUID PRIMARY KEY,
    ticket_id UUID NOT NULL REFERENCES tickets(id),
    event_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE processing_logs (
    id UUID PRIMARY KEY,
    ticket_id UUID NOT NULL REFERENCES tickets(id),
    stage VARCHAR(100) NOT NULL,
    level VARCHAR(50) NOT NULL,
    message TEXT NOT NULL,
    metadata_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE notifications (
    id UUID PRIMARY KEY,
    ticket_id UUID NOT NULL REFERENCES tickets(id),
    recipient VARCHAR(255) NOT NULL,
    channel VARCHAR(50) NOT NULL,
    template_key VARCHAR(100) NOT NULL,
    status VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    sent_at TIMESTAMPTZ
);

CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_email ON tickets(requester_email);
CREATE INDEX idx_tickets_phone ON tickets(requester_phone);
CREATE INDEX idx_tickets_sla_due_at ON tickets(sla_due_at);
CREATE INDEX idx_email_messages_ticket_id ON email_messages(ticket_id);
CREATE INDEX idx_email_messages_in_reply_to ON email_messages(in_reply_to);
CREATE INDEX idx_documents_ticket_id ON documents(ticket_id);
CREATE INDEX idx_documents_document_number ON documents(document_number);
CREATE INDEX idx_timeline_events_ticket_id ON timeline_events(ticket_id);
CREATE INDEX idx_notifications_ticket_id ON notifications(ticket_id);
