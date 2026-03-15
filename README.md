<<<<<<< HEAD
# Email-Driven CRM Onboarding Automation

This project implements a backend system that ingests inbound emails, stores raw payloads, extracts attachments, creates onboarding tickets, validates document data, records event timelines, and sends queued notifications asynchronously.

## Stack

- FastAPI for ingestion and admin APIs
- PostgreSQL for ticket, document, log, and timeline persistence
- Redis for rate limiting and Celery broker/result backend
- Celery workers for non-blocking processing, retries, and SLA monitoring
- Docker Compose for local orchestration
- Local object-style storage mounted at `/data/storage`

## Architecture

### Components

- `api`: receives inbound email payloads, enforces rate limits, and exposes admin/search endpoints.
- `worker`: runs the processing pipeline asynchronously.
- `beat`: schedules SLA monitoring.
- `db`: PostgreSQL persistence.
- `redis`: queue broker, result backend, and rate-limit store.

### Processing flow

1. `POST /email/inbound` accepts the inbound email payload with body text and base64 attachments.
2. The API computes idempotency keys from `message_id` and a raw payload hash.
3. The raw email, extracted email fields, and attachments are stored.
4. A Celery task moves the ticket through `received -> processing -> awaiting_validation -> approved/rejected/requires_manual_review/failed`.
5. Each stage writes timeline events and processing logs.
6. Notifications are queued and sent asynchronously.
7. A periodic SLA task flags tickets that exceed the configured SLA window.

## Requirement Mapping

- Concurrent ingestion: FastAPI + Redis-backed rate limiting + Celery queueing.
- Idempotency: unique `message_id` and `raw_email_hash`.
- Duplicate detection: email, phone, document number, and document hash checks.
- Thread detection: `in_reply_to` and `references` resolve replies back to the original ticket.
- Document handling: size/format validation, content hashing, storage path persistence, metadata tracking.
- Virus scan simulation: every document enters `scanning` and is marked `safe` unless the filename contains `virus`.
- Ticket locking: workers set `locked_at`/`locked_by` and use `FOR UPDATE SKIP LOCKED`.
- Search: list endpoint supports `q`, `status`, `email`, `phone`, and `document_number`.
- Metrics: `/metrics` exposes counters and a processing-time histogram for Prometheus scraping.
- Reprocessing: `POST /tickets/{id}/reprocess`.

## Project Structure

```text
app/
  api/            # FastAPI routes
  core/           # settings
  db/             # SQLAlchemy base/session
  models/         # ORM entities and enums
  schemas/        # request/response models
  services/       # ingestion, validation, storage, notifications
  workers/        # Celery app and tasks
db/
  schema.sql      # relational schema snapshot
sample_requests.http
```

## Data Model Summary

- `tickets`: onboarding ticket record, status, priority, SLA, duplicate linkage, worker lock.
- `email_messages`: raw inbound email records and thread headers.
- `documents`: attachment metadata, storage location, hash, scan state, extracted fields.
- `timeline_events`: user-facing ticket activity log.
- `processing_logs`: internal pipeline log trail.
- `notifications`: queued and sent notification events.
- `agents`: assignment engine pool.

## API Endpoints

- `POST /email/inbound`
- `GET /tickets`
- `GET /tickets/{id}`
- `PATCH /tickets/{id}/status`
- `GET /tickets/{id}/timeline`
- `GET /tickets/{id}/documents`
- `GET /tickets/{id}/notifications`
- `POST /tickets/{id}/reprocess`
- `GET /health`
- `GET /metrics`

## Running Locally

1. Copy `.env.example` to `.env`.
2. Start the stack:

```bash
docker compose up --build
```

3. Open the API at [http://localhost:8000/docs](http://localhost:8000/docs).

## Notes on Parsing

This implementation uses deterministic parsing and simulated document extraction so the full workflow is runnable without external OCR services. Aadhaar DOB and address extraction are mocked during processing and compared against email-provided values. In a production rollout, this layer should be swapped with OCR/IDP providers.

## Sample Inbound Payload

See [sample_requests.http](/C:/Users/Administrator/Documents/Playground/sample_requests.http) for ready-to-run requests.

## Failure Handling

- Celery tasks retry automatically up to 3 times with backoff.
- Failed tickets are marked `failed` with `last_error`.
- Notifications remain auditable in the `notifications` table.
- SLA breaches create timeline entries and notifications.

## High-Volume Considerations

- API requests are short-lived and only enqueue work.
- Worker concurrency is configurable with Celery.
- Redis absorbs burst traffic and backpressure.
- PostgreSQL indexes support ticket search and duplicate lookups.
- Local storage can be replaced by S3-compatible object storage without changing the document model.

## Remaining Gaps

- Document extraction is simulated instead of OCR-backed.
- Notification delivery is simulated as queued/sent records rather than SMTP integration.
- No Alembic migration history is included; schema is auto-created on startup and mirrored in `db/schema.sql`.
=======
# Email-Driven-CRM-onboarding-Automation-System
>>>>>>> ce12be6f7709662677f4fe95430e75ac38275056
