"""Module: lc / sending a pack to the bank and recording the LC.
emailPack queues the approved pack to the issuing bank through the outbound engine, only when a
user presses send after seeing the email. recordLc stores the LC number and issue date the user
types; when every LC of the trade is issued, Step 5 is approved through the step engine.
Scope: BRD S5-X04, S5-A09; defaults Q12, Q-S5-X04-1, Q-P-X20-1
"""

import re
from datetime import date

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.lc import drafts
from apps.lc.files import pack_files
from apps.lc.handlers import text_of
from apps.lc.models import LCApplication
from apps.lc.packs import Status, open_pack, require_state
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.trades import steps

# The one rule for an LC number, the same as on the screen: 4 to 24 letters, digits, "/", "-" or ".".
LC_NUMBER = re.compile(r"[A-Z0-9/.-]{4,24}")


def recipients_of(app, email: dict) -> tuple[str, ...]:
    """Purpose:  The checked addresses of the pack email; the bank's own address must be one of them.
    Inputs:   app - the pack; email - the EmailDraft body.
    Output:   the addresses (to and cc together).
    Errors:   InvalidTransition when the Bank Master has no address; ValidationFailed otherwise.
    Security: OWASP A03 - every address checked by the outbound engine.
    Scope:    BRD S5-X04 (the bank's contact address in the Bank Master)
    """
    # To and cc, checked.
    listed = outbound.addresses(",".join(text_of(email.get(key), 2000) for key in ("to", "cc")))
    # Bank Master address.
    bank_address = app.bank.rfq_email.lower()
    # None recorded.
    if not bank_address:
        # Plain sentence.
        refuse("Add the bank's email address in the Bank Master first.", code="BANK_EMAIL_MISSING")
    # It must be a recipient.
    if bank_address not in {address.lower() for address in listed}:
        # Plain message.
        raise ValidationFailed(
            code="MAIL_TO_INVALID", message=f"Send the pack to the bank's address: {bank_address}."
        )
    # Only the bank and the company.
    outbound.bank_and_company_only(listed, bank_address)
    # Addresses.
    return listed


def draft_of(app, email) -> outbound.Draft:
    """Purpose:  The outbound email for a pack, from the draft the user saw and maybe changed.
    Inputs:   app - the pack; email - the EmailDraft body.
    Output:   the Draft with the pack files attached.
    Errors:   ValidationFailed for a bad shape, address or empty subject.
    Security: OWASP A03 - sizes checked; the files are chosen by the server, never by the client.
    Scope:    BRD S5-X04
    """
    # An object only.
    if not isinstance(email, dict):
        # Plain message.
        raise ValidationFailed(code="MAIL_INVALID", message="Send the email as to, cc, subject and body.")
    # Subject and body.
    subject, body = text_of(email.get("subject"), 300), text_of(email.get("body"), 20000)
    # A subject is needed.
    if not subject:
        # Plain message.
        raise ValidationFailed(code="MAIL_SUBJECT_INVALID", message="Write a subject.")
    # The email.
    return outbound.Draft(
        OutboundEmail.Purpose.LC_PACK, recipients_of(app, email), subject, body, pack_files(app), app.trade
    )


def email_pack(trade, body: dict, user) -> str:
    """Purpose:  Command emailPack: queue the approved pack to the issuing bank.
    Inputs:   trade; body {"bank", "email"}; user - who presses send.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the pack is not approved; ValidationFailed for the email.
    Security: OWASP A04 - only an approved pack leaves Emami, and only on this command.
    Scope:    BRD S5-X04, S5-A09; default Q-S5-X04-1
    """
    # The pack.
    app = open_pack(trade, body)
    # Approved packs only.
    require_state(app, {Status.APPROVED}, "Only an approved pack can be emailed to the bank.")
    # The email.
    draft = draft_of(app, body["email"])
    # Queue it.
    app.sent_email, app.status = outbound.queue(draft, user), Status.SENT
    # Who sent it, and when; an earlier failure is over.
    app.sent_at, app.sent_by, app.send_failure = timezone.now(), user, ""
    # Save.
    app.save(update_fields=["sent_email", "status", "sent_at", "sent_by", "send_failure", "updated_at"])
    # Audit sentence.
    return f"Emailed the LC pack for {app.bank} to {', '.join(draft.to)}"


def note_outcome(email: OutboundEmail, _conversation: str) -> None:
    """Purpose:  Give a pack back for sending when its email failed.
    Inputs:   email - the pack email after its send job; _conversation - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A10 - a failed send is never shown as sent; A09 - the failure is in the history.
    Scope:    BRD S5-A09, S5-X04; default Q13
    """
    # The pack this email carried, unless it was sent again since.
    app = LCApplication.objects.filter(sent_email=email).select_related("bank", "trade").first()
    # Sent, or no pack to change.
    if app is None or email.status != OutboundEmail.Status.FAILED:
        # Nothing to do.
        return
    # Approved again; a pack on hold or issued since then keeps its state.
    app.status = Status.APPROVED if app.status == Status.SENT else app.status
    # It never went out; the screen shows why.
    app.sent_at, app.sent_by, app.send_failure = None, None, email.failure_reason
    # Save.
    app.save(update_fields=["status", "sent_at", "sent_by", "send_failure", "updated_at"])
    # History row.
    record_action(None, "LC_SEND_FAILED", app.trade, f"The email to {app.bank} failed: {app.send_failure}")


def lc_number_of(body: dict, app) -> str:
    """Purpose:  Read and check the LC number the user typed.
    Inputs:   body - with "lcNo"; app - the pack it is for.
    Output:   the LC number in capitals.
    Errors:   ValidationFailed for a bad form or a number already on another LC.
    Security: OWASP A03 - form checked; no duplicate LC numbers.
    Scope:    BRD S5-A09; default Q12
    """
    # Capitals, trimmed.
    number = str(body["lcNo"]).strip().upper()
    # Form as on the bank advice.
    if not LC_NUMBER.fullmatch(number):
        # Plain message.
        raise ValidationFailed(
            code="LC_NUMBER_INVALID",
            message="Enter the LC number as 4 to 24 letters, digits, slashes, hyphens or dots.",
        )
    # Not on another live LC.
    if (
        LCApplication.objects.filter(lc_number=number)
        .exclude(pk=app.pk)
        .exclude(status=Status.CANCELLED)
        .exists()
    ):
        # Plain message.
        raise ValidationFailed(
            code="LC_NUMBER_TAKEN", message="This LC number is already recorded on another LC."
        )
    # The number.
    return number


def issue_date_of(body: dict) -> date:
    """Purpose:  Read and check the LC issue date the user typed.
    Inputs:   body - with "issuedOn".
    Output:   the date.
    Errors:   ValidationFailed for a text that is not a date or a date in the future.
    Security: OWASP A03 - parsed, never stored as typed.
    Scope:    default Q12
    """
    # Strict ISO date.
    try:
        # Date part only.
        issued = date.fromisoformat(str(body["issuedOn"])[:10])
    except ValueError:  # failure path
        # Plain message.
        raise ValidationFailed(code="ISSUE_DATE_INVALID", message="Enter the issue date as a date.") from None
    # Not in the future.
    if issued > timezone.localdate():
        # Plain message.
        raise ValidationFailed(code="ISSUE_DATE_INVALID", message="The issue date cannot be in the future.")
    # The date.
    return issued


def record_lc(trade, body: dict, user) -> str:
    """Purpose:  Command recordLc: store the LC number and issue date; close Step 5 when all are issued.
    Inputs:   trade; body {"bank", "lcNo", "issuedOn"}; user - who records it.
    Output:   the audit sentence.
    Errors:   ValidationFailed; InvalidTransition when the pack is not approved or sent.
    Security: OWASP A09 - audited; the step closes through the step engine only.
    Scope:    BRD S5-A09, S5-X04 (manual submission after download is allowed); default Q12
    """
    # The pack.
    app = open_pack(trade, body)
    # After approval.
    require_state(app, {Status.APPROVED, Status.SENT}, "Approve the pack before recording its LC number.")
    # Typed values.
    app.lc_number, app.issued_on, app.status = lc_number_of(body, app), issue_date_of(body), Status.ISSUED
    # Save.
    app.save(update_fields=["lc_number", "issued_on", "status", "updated_at"])
    # Audit sentence, plus the step approval when it closes.
    return f"Recorded LC {app.lc_number} issued on {app.issued_on} by {app.bank}{finish(trade, user)}"


def finish(trade, user) -> str:
    """Purpose:  Approve Step 5 through the step engine once every live LC is issued.
    Inputs:   trade; user - who recorded the last LC.
    Output:   "" or the step engine's sentence, to add to the audit sentence.
    Errors:   none of its own.
    Security: none.
    Scope:    BRD S5-A09
    """
    # Not done yet.
    if drafts.ready(trade):
        # Nothing to add.
        return ""
    # The one way to move a trade.
    return ". " + steps.approve(trade, {"step": 5, "note": "All LCs issued"}, user)
