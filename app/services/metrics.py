from prometheus_client import Counter, Histogram


EMAILS_PROCESSED = Counter("emails_processed_total", "Inbound emails accepted")
TICKETS_CREATED = Counter("tickets_created_total", "Tickets created")
VALIDATION_FAILURES = Counter("validation_failures_total", "Validation failures")
PROCESSING_RETRIES = Counter("processing_retries_total", "Task retries")
PROCESSING_TIME = Histogram("ticket_processing_seconds", "Ticket processing duration")
