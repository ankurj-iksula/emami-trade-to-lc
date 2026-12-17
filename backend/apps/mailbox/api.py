"""Module: mailbox / mailbox API.
The mail list, re-reading chosen emails, checking the mailbox now, one email's link and type, and
the mailbox settings panel with its confidence thresholds.
Scope: SOW steps 1-5 (mail intake), P-M14 (single mailbox); API_CONTRACT mailbox and settings calls
"""

import re

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import record_action
from apps.core.errors import AccessDenied, ValidationFailed
from apps.core.roles import Area, can_change, can_view
from apps.core.views import require_admin
from apps.mailbox import panel
from apps.mailbox.mails import all_mails
from apps.mailbox.models import InboundEmail
from apps.mailbox.patch import patch_mail
from apps.trades.api import require_any_role
from apps.trades.steps import STEP_AREA

# Inbound email ids as the screen writes them.
INBOUND_ID = re.compile(r"^in-(\d{1,12})$")
# Most emails one request may re-read.
PROCESS_MAX = 100
# Step of bank quotes and RFQs.
FINANCING_STEP = 4
# Email states a user may send for reading again (failed or not linked).
REREAD_STATES = (
    InboundEmail.Status.RECEIVED,
    InboundEmail.Status.EXTRACTED,
    InboundEmail.Status.IGNORED,
    InboundEmail.Status.FAILED,
)


def require_step_right(user, change: bool) -> None:
    """Purpose:  Stop users with no view (or change) right on any of steps 1 to 5.
    Inputs:   user - the request user; change - True to need a change right.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - rights come from roles.py through the step areas.
    Scope:    SOW steps 1-5 (the mailbox serves every step)
    """
    # Rule to test.
    check = can_change if change else can_view
    # Any step area is enough.
    if not any(check(user, area) for area in STEP_AREA.values()):
        # Refuse.
        raise AccessDenied(code="MAILBOX_DENIED", message="You do not have access to do this.")


@api_view(["GET"])
def mail_list(request: Request) -> Response:
    """Purpose:  Received emails, hand uploads and sent emails, newest first.
    Inputs:   request - GET.
    Output:   list of Mail dicts.
    Errors:   AccessDenied.
    Security: OWASP A01 - view right on any step area.
    Scope:    API_CONTRACT GET /mails
    """
    # View right.
    require_step_right(request.user, change=False)
    # Screen shape; bank quotes and RFQs only for financing viewers (default Q-S6-A06-1).
    return Response(visible_mails(all_mails(), can_view(request.user, Area.FINANCING)))


def visible_mails(rows: list[dict], financing: bool) -> list[dict]:
    """Purpose:  Leave out the Step 4 mails (bank quotes and RFQs) for users without the financing view.
    Inputs:   rows - Mail dicts; financing - the user may view financing.
    Output:   the rows the user may see.
    Errors:   none.
    Security: OWASP A01 - quotes hold funding codes and costs (default Q-S6-A06-1).
    Scope:    contract mails; SOW step 4
    """
    # Every row for financing viewers, else all but Step 4 mails.
    return rows if financing else [row for row in rows if row.get("step") != FINANCING_STEP]


@api_view(["PATCH"])
def mail_update(request: Request, mail_id: str) -> Response:
    """Purpose:  Change one email: its trade link, its type, or the "not relevant" mark.
    Inputs:   request - PATCH with a MailPatch body; mail_id - "in-<id>".
    Output:   the updated Mail dict.
    Errors:   AccessDenied, NotFound, ValidationFailed, InvalidTransition, UpstreamFailed.
    Security: OWASP A01 change right of the email's step, checked in patch_mail; A09 audited.
    Scope:    contract updateMail (unlinked list, Q-S1-A01-1)
    """
    # Change right on some step first.
    require_step_right(request.user, change=True)
    # Shape and audit inside.
    return Response(patch_mail(mail_id, request.data, request.user))


def wanted_ids(body) -> list[int]:
    """Purpose:  Read the email ids of a re-read request.
    Inputs:   body - {"ids": ["in-12", ...]}.
    Output:   the email ids as numbers.
    Errors:   ValidationFailed for a missing list, too many ids or an id of another form.
    Security: OWASP A03 - fixed id form and a size limit.
    Scope:    API_CONTRACT POST /mails/process
    """
    # The list.
    ids = body.get("ids") if isinstance(body, dict) else None
    # A list of 1 to 100 texts of the right form.
    if not (isinstance(ids, list) and 0 < len(ids) <= PROCESS_MAX):
        # Plain message.
        raise ValidationFailed(code="MAILS_IDS", message="Choose between 1 and 100 emails.")
    # Numbers of received email ids.
    return inbound_numbers(ids)


def inbound_numbers(ids: list) -> list[int]:
    """Purpose:  Turn "in-<n>" ids into email numbers.
    Inputs:   ids - list from the body.
    Output:   the numbers.
    Errors:   ValidationFailed when any id is not a received email id.
    Security: OWASP A03 - fixed id form.
    Scope:    API_CONTRACT POST /mails/process
    """
    # Matches.
    found = [INBOUND_ID.match(str(item)) for item in ids]
    # Every id must be a received email id.
    if not all(found):
        # Plain message.
        raise ValidationFailed(code="MAILS_IDS", message="Only received emails can be read again.")
    # Numbers.
    return [int(match.group(1)) for match in found]


@api_view(["POST"])
def process_mails(request: Request) -> Response:
    """Purpose:  Send chosen failed or unlinked emails for reading again.
    Inputs:   request - POST {"ids": [...]}.
    Output:   {"processed": count queued}.
    Errors:   AccessDenied, ValidationFailed.
    Security: OWASP A01 change right on any step; A09 one audit row per email.
    Scope:    API_CONTRACT POST /mails/process
    """
    # Change right.
    require_step_right(request.user, change=True)
    # Emails that may be read again; linked or in-progress ones are left alone.
    emails = list(InboundEmail.objects.filter(pk__in=wanted_ids(request.data), status__in=REREAD_STATES))
    # Imported here to keep the jobs module out of URL loading.
    from apps.extraction.jobs import queue_email  # noqa: PLC0415 - avoids import cycle at start-up

    # Audit, then queue after the rows are saved.
    with transaction.atomic():
        # One row per email.
        for email in emails:
            # Who asked.
            record_action(request.user, "EMAIL_REREAD", email, "Sent for reading again")
    # One job per email.
    list(map(queue_email, (email.pk for email in emails)))
    # Count.
    return Response({"processed": len(emails)})


@api_view(["POST"])
def sync_mailbox(request: Request) -> Response:
    """Purpose:  Check the mailbox now instead of waiting for the next scheduled run.
    Inputs:   request - POST.
    Output:   the MailboxSettings dict with the new check time.
    Errors:   AccessDenied; UpstreamFailed (502) when the mailbox cannot be read.
    Security: OWASP A01 change right on any step; A09 audited.
    Scope:    API_CONTRACT POST /mailbox/sync
    """
    # Change right.
    require_step_right(request.user, change=True)
    # Imported here to keep the jobs module out of URL loading.
    from apps.extraction.jobs import poll_mailbox  # noqa: PLC0415 - avoids import cycle at start-up

    # Same job the schedule runs.
    count = poll_mailbox()
    # Time of this check.
    row = panel.mark_synced()
    # Audit row on the setting, when it exists.
    if row is not None:
        # Who asked and what came in.
        record_action(request.user, "MAILBOX_SYNC", row, f"Mailbox checked: {count} new emails")
    # Panel.
    return Response(panel.mailbox_settings())


@api_view(["GET"])
def mailbox_settings(request: Request) -> Response:
    """Purpose:  The mailbox panel and the confidence thresholds.
    Inputs:   request - GET.
    Output:   the MailboxSettings dict.
    Errors:   AccessDenied for users with no role.
    Security: OWASP A01 - every role reads it (review screens use the thresholds); no secret is sent.
    Scope:    API_CONTRACT GET /settings/mailbox
    """
    # Any role.
    require_any_role(request.user)
    # Panel.
    return Response(panel.mailbox_settings())


@api_view(["PUT"])
def save_thresholds(request: Request) -> Response:
    """Purpose:  Set the confidence thresholds.
    Inputs:   request - PUT {"high", "medium"}.
    Output:   the MailboxSettings dict.
    Errors:   AccessDenied; ValidationFailed unless 0 <= medium < high <= 100.
    Security: OWASP A01 admin only; A03 checked numbers; A09 audited.
    Scope:    API_CONTRACT PUT /settings/thresholds
    """
    # Admin only.
    require_admin(request.user)
    # Save and audit together.
    with transaction.atomic():
        # Checked save.
        row = panel.save_thresholds(request.data)
        # Audit row on the setting, when it exists.
        if row is not None:
            # New values.
            note = f"Confidence thresholds: {request.data['high']} and {request.data['medium']}"
            # Audit row.
            record_action(request.user, "THRESHOLDS_SAVED", row, note)
    # Panel.
    return Response(panel.mailbox_settings())
