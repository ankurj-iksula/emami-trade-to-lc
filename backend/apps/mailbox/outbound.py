"""Module: mailbox / outbound email engine.
The one way the application sends email: RFQs to banks, LC packs to banks and scheduled reports.
A step module builds a Draft; this engine stores it, queues the send job and records the outcome.
The user has already seen and may have changed the draft on screen (API_CONTRACT EmailDraft).
Scope: D17 (outbound email from the shared mailbox), BRD S4-A03, S5-A09, S6-A07
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from pathlib import PurePosixPath

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django_q.tasks import async_task

from apps.core.errors import AppError, ValidationFailed
from apps.core.providers import file_store, mail_client
from apps.mailbox.messages import MailFile, OutgoingMail
from apps.mailbox.models import OutboundEmail

# Structured job log.
log = logging.getLogger("trade_lc.jobs")
# Most recipients on one email.
MAX_RECIPIENTS = 20
# What a step module does once an email of its purpose went out or failed, by purpose.
OUTCOMES: dict[str, Callable[[OutboundEmail, str], None]] = {}


@dataclass(frozen=True)
class Draft:
    """An email ready to send: who, what, which stored files, for which trade and purpose."""

    # Purpose code, for example OutboundEmail.Purpose.RFQ.
    purpose: str
    # Recipient addresses.
    to: tuple[str, ...]
    # Subject line.
    subject: str
    # Plain-text body.
    body: str
    # Stored file paths to attach.
    files: tuple[str, ...] = field(default_factory=tuple)
    # Trade the email belongs to, or None.
    trade: object = None


def addresses(text: str) -> tuple[str, ...]:
    """Purpose:  Split and check a comma or semicolon separated address list.
    Inputs:   text - addresses as typed.
    Output:   the checked addresses.
    Errors:   ValidationFailed for an empty list, a bad address or too many addresses.
    Security: OWASP A03 - only valid addresses reach the mail adapter (no header injection).
    Scope:    D17
    """
    # Split on commas and semicolons.
    parts = tuple(filter(None, (p.strip() for p in str(text).replace(";", ",").split(","))))
    # At least one, not too many.
    if not 0 < len(parts) <= MAX_RECIPIENTS:
        # Plain message.
        raise ValidationFailed(code="MAIL_TO_INVALID", message="Enter between 1 and 20 email addresses.")
    # Each must be a real address.
    for part in parts:
        # One check.
        check_address(part)
    # Checked list.
    return parts


def domain_of(address: str) -> str:
    """Purpose:  The domain of an email address, in lower case.
    Inputs:   address - the address.
    Output:   the part after the last "@", or "" when there is none.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W03, S5-W09
    """
    # After the last "@".
    return address.rpartition("@")[2].strip().lower() if "@" in (address or "") else ""


def bank_and_company_only(listed: tuple[str, ...], bank_address: str) -> None:
    """Purpose:  Refuse a bank email that is also sent to an address outside the bank and the company.
    Inputs:   listed - checked To and cc addresses; bank_address - the bank's address in the Bank Master.
    Output:   none.
    Errors:   ValidationFailed naming the first address that is not allowed.
    Security: OWASP A01 - trade, LC and quote data never leave by a copy to a private or outside address.
    Scope:    BRD S4-W03, S5-W09
    """
    # Domains that may receive it.
    allowed = {domain_of(bank_address), settings.COMPANY_MAIL_DOMAIN.lower()}
    # First address outside them.
    outside = next((address for address in listed if domain_of(address) not in allowed), None)
    # Refuse it.
    if outside is not None:
        # Plain message.
        raise ValidationFailed(
            code="MAIL_TO_OUTSIDE", message=f"{outside} is outside the bank and the company. Remove it."
        )


def check_address(address: str) -> None:
    """Purpose:  Check one email address.
    Inputs:   address - the address.
    Output:   none.
    Errors:   ValidationFailed for an address that is not valid.
    Security: OWASP A03 - no header injection through an address.
    Scope:    D17
    """
    try:
        # Django's own check.
        validate_email(address)
    except ValidationError as error:  # failure path
        # Plain message.
        raise ValidationFailed(
            code="MAIL_TO_INVALID", message="One of the email addresses is not valid."
        ) from error


def on_outcome(purpose: str, handler: Callable[[OutboundEmail, str], None]) -> None:
    """Purpose:  Let a step module hear how the emails of one purpose went.
    Inputs:   purpose - email purpose; handler - called with the email row and the conversation id
              the mail client gave ("" when none).
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    D17; defaults Q13, Q-S4-A04-1
    """
    # One handler per purpose.
    OUTCOMES[purpose] = handler


def queue(draft: Draft, user) -> OutboundEmail:
    """Purpose:  Store an email as queued and start its send job once the command is saved.
    Inputs:   draft - the email; user - who pressed send, or None for the scheduler.
    Output:   the queued row.
    Errors:   ValidationFailed for a header with a line break.
    Security: OWASP A03 - no line breaks in the subject; A09 - the sender is recorded.
    Scope:    D17
    """
    # A line break in a header could add headers.
    if "\n" in draft.subject or "\r" in draft.subject:
        # Plain message.
        raise ValidationFailed(code="MAIL_SUBJECT_INVALID", message="The subject must be one line.")
    # Stored row.
    outbound = OutboundEmail.objects.create(
        purpose=draft.purpose,
        trade=draft.trade,
        to_addresses=",".join(draft.to),
        subject=draft.subject[:500],
        body_text=draft.body,
        attachment_paths="\n".join(draft.files),
        status=OutboundEmail.Status.QUEUED,
        sent_by=user,
    )
    # Background send (inline when Q_SYNC is on), after the step module has stored its own row.
    transaction.on_commit(partial(async_task, "apps.mailbox.outbound.send_job", outbound.pk))
    # Queued row.
    return outbound


def to_mail(outbound: OutboundEmail, store) -> OutgoingMail:
    """Purpose:  Turn a stored email row into the adapter's mail shape, with its files.
    Inputs:   outbound - the email row; store - file store.
    Output:   the mail to send.
    Errors:   NotFound or UpstreamFailed when a file cannot be read.
    Security: none.
    Scope:    D17
    """
    # Stored file paths, one per line.
    paths = [line for line in outbound.attachment_paths.splitlines() if line.strip()]
    # Files with their stored names.
    files = tuple(MailFile(PurePosixPath(p).name, "application/octet-stream", store.read(p)) for p in paths)
    # Mail shape.
    return OutgoingMail(
        to=tuple(outbound.to_addresses.split(",")),
        subject=outbound.subject,
        body_text=outbound.body_text,
        files=files,
    )


def send_job(outbound_id: int) -> str:
    """Purpose:  Job: send one queued email, record the outcome and tell the step module.
    Inputs:   outbound_id - id of the queued email.
    Output:   the final status.
    Errors:   none; failures are stored on the row with a plain reason.
    Security: OWASP A10 - a failed send stays visible and is never shown as sent.
    Scope:    D17; default Q13
    """
    # The email row.
    outbound = OutboundEmail.objects.get(pk=outbound_id)
    # Sent, or marked failed.
    conversation = deliver(outbound)
    # The step module of this purpose, if it wants to know.
    handler = OUTCOMES.get(outbound.purpose)
    # Both saved together.
    with transaction.atomic():
        # Save the outcome.
        outbound.save(update_fields=["status", "sent_at", "failure_reason"])
        # Reports have no handler.
        if handler is not None:
            # For example a failed LC pack goes back to approved.
            handler(outbound, conversation)
    # Final state.
    return outbound.status


def deliver(outbound: OutboundEmail) -> str:
    """Purpose:  Hand one email to the mail client and set its status, not saved yet.
    Inputs:   outbound - the email row.
    Output:   the conversation id of the sent message when the mail client gives one, else "".
    Errors:   none; a failure sets the status and a plain reason.
    Security: OWASP A09 - the log holds the error code only.
    Scope:    D17; default Q-S4-A04-1
    """
    try:
        # Send through the configured adapter (Graph, or the local drop folder).
        conversation = mail_client().send(to_mail(outbound, file_store()))
    except AppError as error:  # failure path
        # Visible failure with a reason a user can read.
        outbound.status, outbound.failure_reason = OutboundEmail.Status.FAILED, error.message[:300]
        # One log line with the code only.
        log.warning(
            "send_failed", extra={"event": "send_failed", "code": error.code, "outbound_id": outbound.pk}
        )
        # Nothing was sent.
        return ""
    # Success.
    outbound.status, outbound.sent_at = OutboundEmail.Status.SENT, datetime.now(UTC)
    # Thread of the sent message, if known.
    return conversation or ""
