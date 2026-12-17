"""Module: mailbox / mail list shapes.
Turns stored inbound and outbound emails into the Mail shape of frontend/src/api/types.ts, and
holds the mailbox settings (address, last check, confidence thresholds).
Scope: SOW steps 1-5 (mail intake view), D17 (sent items), proposal P-M14 (single mailbox)
"""

from datetime import UTC, datetime, timedelta

from django.conf import settings

from apps.core.errors import ValidationFailed
from apps.core.providers import is_filled
from apps.mailbox.models import DocumentKind, InboundEmail, OutboundEmail
from apps.masters.models import AppSetting, setting

# Screen type and step of each document kind.
KIND_TYPE = {
    DocumentKind.TRADE_CONFIRMATION: ("tc", 1),
    DocumentKind.SALES_CONTRACT: ("sc", 2),
    DocumentKind.VESSEL_NOMINATION: ("vn", 3),
    DocumentKind.VESSEL_UPDATE: ("vn", 3),
    DocumentKind.BANK_QUOTE: ("quote", 4),
}
# Screen type and step of each outbound purpose.
PURPOSE_TYPE = {OutboundEmail.Purpose.RFQ: ("quote", 4), OutboundEmail.Purpose.LC_PACK: ("lc", 5)}
# Screen state of each inbound status.
INBOUND_STATE = {"received": "new", "classified": "new", "extracted": "done", "linked": "done"}
# Screen state of each outbound status.
OUTBOUND_STATE = {"sent": "done"}
# Setting keys of the confidence thresholds (percent).
THRESHOLD_KEYS = ("confidence_high", "confidence_medium")
# Highest percent a threshold may take.
PERCENT_MAX = 100


def inbound_mail(email: InboundEmail) -> dict:
    """Purpose:  One received email in the Mail shape.
    Inputs:   email - the stored email, with attachments prefetched.
    Output:   the Mail dict.
    Errors:   none.
    Security: the storage path of files is never sent; only the file id.
    Scope:    SOW steps 1-5 automation line 1
    """
    # Screen type and step; other kinds show as "other".
    kind_type, step = KIND_TYPE.get(email.kind, ("other", None))
    # Mail shape.
    return file_parts(email) | {
        "id": f"in-{email.pk}",
        "box": "in",
        "from": email.sender,
        "name": email.sender,
        "subject": email.subject,
        "type": kind_type,
        "confidence": round((email.kind_confidence or 0) * 100),
        "time": email.received_at.isoformat(timespec="minutes"),
        "trade": str(email.trade_id) if email.trade_id else None,
        "step": step,
        "state": INBOUND_STATE.get(email.status, "waiting"),
        "unread": email.status == "received",
        "kind": email.failure_reason or email.get_kind_display(),
        "body": email.body_text[:20000],
    }


def file_parts(email: InboundEmail) -> dict:
    """Purpose:  The first file of an email in the Mail shape (id and name, and size).
    Inputs:   email - the stored email, with attachments prefetched.
    Output:   {"file", "size"}; both None when the email has no file.
    Errors:   none.
    Security: the storage path is never sent; "file" is "<id>:<name>" for GET /api/files/{id}.
    Scope:    SOW steps 1-5 (document viewer)
    """
    # First file, if any.
    first = next(iter(email.attachments.all()), None)
    # No file.
    if first is None:
        # Empty parts.
        return {"file": None, "size": None}
    # Id and name, and size in KB.
    return {"file": f"{first.pk}:{first.filename}", "size": f"{first.size_bytes // 1024} KB"}


def outbound_mail(email: OutboundEmail) -> dict:
    """Purpose:  One email the system sent (or is sending) in the Mail shape.
    Inputs:   email - the outbound row.
    Output:   the Mail dict.
    Errors:   none.
    Security: none.
    Scope:    D17
    """
    # Screen type and step.
    kind_type, step = PURPOSE_TYPE.get(email.purpose, ("report", None))
    # Mail shape; a failed send says so in "kind".
    return {
        "id": f"out-{email.pk}",
        "box": "out",
        "from": email.to_addresses,
        "name": "To: " + email.to_addresses,
        "subject": email.subject,
        "type": kind_type,
        "confidence": 100,
        "time": (email.sent_at or email.created_at).isoformat(timespec="minutes"),
        "trade": str(email.trade_id) if email.trade_id else None,
        "step": step,
        "state": OUTBOUND_STATE.get(email.status, "waiting"),
        "unread": False,
        "kind": f"{email.get_status_display()} {email.failure_reason}".strip(),
        "body": email.body_text[:20000],
        "file": None,
        "size": None,
    }


def all_mails(limit: int = 300) -> list[dict]:
    """Purpose:  Received and sent emails together, newest first.
    Inputs:   limit - most rows of each box.
    Output:   list of Mail dicts.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5; D17
    """
    # Newest received, with files in one extra query.
    inbound = InboundEmail.objects.prefetch_related("attachments").order_by("-received_at")[:limit]
    # Newest sent.
    outbound = OutboundEmail.objects.order_by("-created_at")[:limit]
    # Both boxes, newest first.
    rows = [inbound_mail(e) for e in inbound] + [outbound_mail(e) for e in outbound]
    # Sort on the time text (ISO sorts by time).
    return sorted(rows, key=lambda row: row["time"], reverse=True)


def thresholds() -> dict:
    """Purpose:  The confidence thresholds (percent) the review screens use.
    Inputs:   none.
    Output:   {"high", "medium"}.
    Errors:   none.
    Security: none.
    Scope:    see docs/OPEN_QUESTIONS.md (thresholds are an admin setting)
    """
    # Stored as text settings.
    high, medium = (setting(key) for key in THRESHOLD_KEYS)
    # Numbers for the screen.
    return {"high": int(high or 0), "medium": int(medium or 0)}


def save_thresholds(body: dict) -> None:
    """Purpose:  Save new thresholds after checking them.
    Inputs:   body - {"high", "medium"}.
    Output:   none.
    Errors:   ValidationFailed unless 0 <= medium < high <= 100.
    Security: OWASP A03 - numbers only, inside a fixed range.
    Scope:    API_CONTRACT PUT /settings/thresholds
    """
    # Whole numbers only.
    try:
        # Both values.
        high, medium = int(body.get("high")), int(body.get("medium"))
    except (TypeError, ValueError) as error:  # failure path
        # Plain message.
        raise ValidationFailed(code="THRESHOLDS_INVALID", message="Enter whole numbers.") from error
    # Order and range.
    if not 0 <= medium < high <= PERCENT_MAX:
        # Plain message.
        raise ValidationFailed(code="THRESHOLDS_INVALID", message="High must be above medium, both 0 to 100.")
    # Save both.
    for key, value in zip(THRESHOLD_KEYS, (high, medium), strict=True):
        # One row per key.
        AppSetting.objects.filter(key=key).update(value=str(value))


def mailbox_settings() -> dict:
    """Purpose:  The mailbox panel: address, last check, connection and thresholds.
    Inputs:   none.
    Output:   the MailboxSettings dict.
    Errors:   none.
    Security: no secret is sent; only the mailbox address.
    Scope:    P-M14 (single mailbox); D16 (Microsoft Graph)
    """
    # Graph when configured, else the local drop folder.
    graph = is_filled(settings.GRAPH)
    # Emails in the last seven days.
    week = InboundEmail.objects.filter(received_at__gte=datetime.now(UTC) - timedelta(days=7)).count()
    # Panel shape.
    return {
        "address": settings.GRAPH["mailbox"] if graph else "Local drop folder (development)",
        "lastSync": setting("mailbox_last_sync"),
        "connected": graph or settings.MAIL_DROP_DIR.exists(),
        "emailsThisWeek": week,
        "thresholds": thresholds(),
    }
