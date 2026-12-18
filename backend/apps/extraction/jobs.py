"""Module: extraction / background jobs.
Entry points django-q2 calls: poll the mailbox, and process one stored email end to end.
Each job logs one structured line; failures mark the email FAILED with a short reason.
Scope: SOW steps 1-4 (automatic mailbox reading and extraction)
"""

import logging

from django_q.tasks import async_task

from apps.core.errors import AppError
from apps.core.providers import ai_client, document_reader, file_store, mail_client
from apps.extraction.routing import recognise, route
from apps.extraction.schemas import fields_for
from apps.extraction.service import ExtractionService, SourceText
from apps.mailbox.intake import MailIntake
from apps.mailbox.models import DocumentKind, InboundEmail

# Structured job log.
log = logging.getLogger("trade_lc.jobs")
# No text for the AI: the step module reads the file itself.
OWN_READER = SourceText("", "own_reader", 0)


def queue_email(email_id: int) -> None:
    """Purpose:  Queue processing of one stored email.
    Inputs:   email_id - id of the stored email.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # One background job per email (runs inline when Q_SYNC is on).
    async_task("apps.extraction.jobs.process_email", email_id)


def poll_mailbox() -> int:
    """Purpose:  Scheduled job: store new mailbox emails and queue them.
    Inputs:   none.
    Output:   number of new emails.
    Errors:   UpstreamFailed when the mailbox cannot be read; the next run retries.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Intake with the configured adapters.
    count = MailIntake(mail_client(), file_store(), queue_email).poll()
    # One log line per run.
    log.info("mailbox_polled", extra={"event": "mailbox_polled", "count": count})
    # Count for the job result.
    return count


def extraction_service() -> ExtractionService:
    """Purpose:  Build the extraction service with the configured adapters.
    Inputs:   none.
    Output:   the service.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Adapters from the composition root.
    return ExtractionService(document_reader(), ai_client(), file_store())


def process_email(email_id: int) -> str:
    """Purpose:  Job: classify one email, extract its fields and hand it to its step module.
    Inputs:   email_id - id of the stored email.
    Output:   the final email status.
    Errors:   none; a typed error marks the email FAILED with its code.
    Security: OWASP A10 - failures are visible on the email, never silent.
    Scope:    SOW steps 1-4
    """
    # Email to process.
    email = InboundEmail.objects.get(pk=email_id)
    try:
        # Steps for this email.
        run_pipeline(email)
    except AppError as error:  # failure path
        # Visible failure with a stable code.
        email.status, email.failure_reason = InboundEmail.Status.FAILED, error.code
        # Save the two columns.
        email.save(update_fields=["status", "failure_reason"])
        # One log line with the code only.
        log.warning("email_failed", extra={"event": "email_failed", "code": error.code, "email_id": email_id})
    # Final state for the job result.
    return email.status


def source_of(service: ExtractionService, email: InboundEmail, known: str | None) -> SourceText:
    """Purpose:  The text the AI reads of an email.
    Inputs:   service; email; known - the kind a rule found, or None.
    Output:   body plus file text; nothing for a known kind without fields, which has its own reader.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D41
    """
    # An LC plan is not sent to the AI.
    has_own_reader = known is not None and not fields_for(known)
    # Text.
    return OWN_READER if has_own_reader else service.email_text(email)


def run_pipeline(email: InboundEmail) -> None:
    """Purpose:  Read, classify, extract and route one email.
    Inputs:   email - the stored email.
    Output:   none.
    Errors:   AppError subclasses from any step.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Service with the configured adapters.
    service = extraction_service()
    # Kinds that a rule knows, for example the LC plan by its Excel file.
    known = recognise(email)
    # What the AI reads.
    source = source_of(service, email, known)
    # Kind of email.
    kind = service.keep_kind(email, known) if known else service.classify(email, source)
    # Non-trade emails stop here.
    if kind == DocumentKind.OTHER:
        # Already marked IGNORED.
        return
    # Fields for review, linked to the email and its first file.
    extraction = service.extract(kind, source, {"email": email, "attachment": email.attachments.first()})
    # Step module creates or updates its record (and links the email to its trade).
    route(extraction)
    # Trade link as stored by the router.
    email.refresh_from_db(fields=["trade"])
    # Linked only when a trade took it; an unlinked one waits in the mailbox.
    email.status = InboundEmail.Status.LINKED if email.trade_id else InboundEmail.Status.EXTRACTED
    # Save the status.
    email.save(update_fields=["status"])
