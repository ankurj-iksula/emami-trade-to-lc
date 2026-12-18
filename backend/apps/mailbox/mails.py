"""Module: mailbox / mail list shapes.
Turns stored inbound emails, hand uploads and outbound emails into the Mail shape of
frontend/src/api/types.ts. Values the system does not hold (duplicate of, bank) come back null.
Scope: SOW steps 1-5 (mail intake view), D12/D13 (manual upload), D17 (sent items)
"""

from django.db.models import Q

from apps.core.names import display_name
from apps.core.roles import Area
from apps.extraction.models import Extraction
from apps.mailbox.links import kept_kind, reading_trades
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail, OutboundEmail
from apps.trades.steps import STEP_AREA
from apps.vessels.forwarded import is_forwarded
from apps.vessels.timeline import candidates_of

# Screen type and step of each document kind.
KIND_TYPE = {
    DocumentKind.TRADE_CONFIRMATION: ("tc", 1),
    DocumentKind.SALES_CONTRACT: ("sc", 2),
    DocumentKind.VESSEL_NOMINATION: ("vn", 3),
    DocumentKind.VESSEL_UPDATE: ("vu", 3),
    DocumentKind.BANK_QUOTE: ("quote", 4),
    DocumentKind.LC_PLAN: ("plan", None),
}
# Change right of a type that belongs to no step.
KIND_AREA = {DocumentKind.LC_PLAN: Area.LC_PLAN}
# Screen type and step of each outbound purpose.
PURPOSE_TYPE = {
    OutboundEmail.Purpose.RFQ: ("quote", 4),
    OutboundEmail.Purpose.QUOTE_ASK: ("quote", 4),
    OutboundEmail.Purpose.GO_AHEAD: ("quote", 4),
    OutboundEmail.Purpose.LC_PACK: ("lc", 5),
}
# Screen state of each inbound status.
INBOUND_STATE = {"received": "new", "classified": "new", "extracted": "done", "linked": "done"}
# Screen state of each outbound status.
OUTBOUND_STATE = {"sent": "done"}
# Why a forwarded vessel email is not linked yet (Q-S3-M03-1).
FORWARDED = "This email was forwarded. Confirm which trade it belongs to."
# Longest body text sent to the screen.
BODY_MAX = 20000
# Newest rows of each box on the screen, and the most rows with everything that waits for a trade.
BOX_LIMIT, WAITING_LIMIT = 300, 1000
# Where the kind of a row is stored, by the time column of its box.
PLAN_KIND = {"received_at": "kind", "created_at": "extraction__kind"}


def area_of(kind: str) -> Area | None:
    """Purpose:  The area whose change right a document kind needs.
    Inputs:   kind - a document kind.
    Output:   the area, or None for a kind that nobody owns.
    Errors:   none.
    Security: OWASP A01 - one rule for uploads and for changes in the mailbox.
    Scope:    D12, D13; decision D31
    """
    # Step of the kind.
    step = KIND_TYPE.get(kind, (None, None))[1]
    # The step's area, else its own.
    return STEP_AREA[step] if step else KIND_AREA.get(kind)


def link_state(chosen: bool, trade_id, kind: str = "") -> str:
    """Purpose:  The Mail linkState of an email or upload.
    Inputs:   chosen - a user chose or confirmed the link; trade_id - linked trade or None; kind - the
              document kind; an LC plan belongs to no trade, so it never waits for one.
    Output:   "confirmed", "auto" or "none".
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5 (unlinked list)
    """
    # No trade: in the unlinked list.
    if trade_id is None and kind != DocumentKind.LC_PLAN:
        # Not linked.
        return "none"
    # Chosen by a user, or by the system.
    return "confirmed" if chosen else "auto"


def inbound_mail(email: InboundEmail, linked=None) -> dict:
    """Purpose:  One received email in the Mail shape.
    Inputs:   email - the stored email, with attachments prefetched; linked - its reading's trade id.
    Output:   the Mail dict.
    Errors:   none.
    Security: the storage path of files is never sent; only the file id.
    Scope:    SOW steps 1-5 automation line 1
    """
    # Screen type and step; other kinds show as "other".
    kind_type, step = KIND_TYPE.get(email.kind, ("other", None))
    # The trade a user chose, else the one the reading made.
    trade_id = email.trade_id or linked
    # First file; with none, the viewer shows the body text.
    parts = files_view(list(email.attachments.all()))
    # File id of the first file, else of the body.
    parts["fileId"] = parts["fileId"] or f"eml-{email.pk}"
    # Mail shape.
    return (
        parts
        | inbound_head(email)
        | {
            "type": kind_type,
            "trade": str(trade_id) if trade_id else None,
            "step": step,
            "linkState": link_state(email.link_confirmed, trade_id, email.kind),
        }
    )


def inbound_head(email: InboundEmail) -> dict:
    """Purpose:  The fields of a received email that do not depend on its link.
    Inputs:   email - the email.
    Output:   part of the Mail shape.
    Errors:   none.
    Security: body text is cut to its screen size.
    Scope:    contract mails()
    """
    # Shape part.
    return {
        "id": f"in-{email.pk}",
        "box": "in",
        "from": email.sender,
        "name": email.sender,
        "subject": email.subject,
        "confidence": round((email.kind_confidence or 0) * 100),
        "notEnglish": email.not_english,
        "time": email.received_at.isoformat(timespec="minutes"),
        "state": INBOUND_STATE.get(email.status, "waiting"),
        "unread": email.status == "received",
        "kind": email.get_kind_display() if email.kind else "Not read yet",
        "body": email.body_text[:BODY_MAX],
        "unlinkedReason": email.failure_reason or None,
        "duplicateOf": email.duplicate_of or None,
        "bank": None,
        "notRelevant": email.not_relevant,
    }


def files_view(items: list[Attachment]) -> dict:
    """Purpose:  Every file of an email or upload, with the first one as the main file.
    Inputs:   items - the stored files in the order attached.
    Output:   the parts of file_parts for the first file, and "files" with the parts of each.
    Errors:   none.
    Security: the storage path is never sent.
    Scope:    default Q-S4-D04-1 (a bank sends its cost statement next to its quote)
    """
    # Main file, and all of them.
    return file_parts(next(iter(items), None)) | {"files": [file_parts(item) for item in items]}


def file_parts(first: Attachment | None) -> dict:
    """Purpose:  The file of an email or upload in the Mail shape.
    Inputs:   first - the stored file, or None.
    Output:   {"file", "size", "fileId"}; all None when there is no file.
    Errors:   none.
    Security: the storage path is never sent; the file opens at GET /api/files/{fileId}.
    Scope:    SOW steps 1-5 (document viewer)
    """
    # No file.
    if first is None:
        # Empty parts.
        return {"file": None, "size": None, "fileId": None}
    # Name, size in KB and id.
    return {"file": first.filename, "size": f"{first.size_bytes // 1024} KB", "fileId": f"att-{first.pk}"}


def upload_mail(item: Attachment, reading: tuple) -> dict:
    """Purpose:  One file a user uploaded by hand, as a Mail row of the inbox.
    Inputs:   item - the stored file with its uploader; reading - (document kind, trade id or None).
    Output:   the Mail dict.
    Errors:   none.
    Security: only the uploader's address and name are shown.
    Scope:    D12, D13 (manual upload)
    """
    # Kind and trade of the file's reading; a revision that waits has only the file's own trade.
    kind, trade_id = reading[0], reading[1] or item.trade_id
    # Screen type and step.
    kind_type, step = KIND_TYPE.get(kind, ("other", None))
    # Mail shape; an upload has no body.
    return files_view([item]) | {
        "id": f"up-{item.pk}",
        "box": "in",
        "from": getattr(item.uploaded_by, "email", ""),
        "name": "Uploaded by " + display_name(item.uploaded_by, "a user"),
        "subject": item.filename,
        "type": kind_type,
        "confidence": 100,
        "time": item.created_at.isoformat(timespec="minutes"),
        "trade": str(trade_id) if trade_id else None,
        "step": step,
        "state": "waiting" if link_state(True, trade_id, kind) == "none" else "done",
        "unread": False,
        "kind": "Manual upload",
        "body": "",
        "linkState": link_state(True, trade_id, kind),
        "notRelevant": item.not_relevant,
    }


def outbound_mail(email: OutboundEmail) -> dict:
    """Purpose:  One email the system sent (or is sending) in the Mail shape.
    Inputs:   email - the outbound row.
    Output:   the Mail dict.
    Errors:   none.
    Security: none.
    Scope:    D17
    """
    # Screen type and step.
    kind_type, step = PURPOSE_TYPE.get(email.purpose, ("other", None))
    # Mail shape; a failed send says so in "kind".
    return files_view([]) | {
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
        "body": email.body_text[:BODY_MAX],
        "linkState": link_state(True, email.trade_id),
    }


def inbound_mails(emails) -> list[dict]:
    """Purpose:  Several received emails in the Mail shape, with their reading trades in few queries.
    Inputs:   emails - stored emails with attachments prefetched.
    Output:   list of Mail dicts.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Emails as a list.
    emails = list(emails)
    # Reading trade per email.
    readings = reading_trades("email_id", [email.pk for email in emails])
    # Shapes.
    rows = [inbound_mail(email, readings.get(email.pk, (None, None))[1]) for email in emails]
    # Trades to pick from, for vessel updates that are not linked.
    return with_candidates(rows)


def waits_for_trade(row: dict) -> bool:
    """Purpose:  Say whether a mail row is a vessel update that no trade has taken yet.
    Inputs:   row - a Mail dict.
    Output:   True when it needs a user.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-1
    """
    # Right type, no trade.
    return row["type"] == "vu" and not row["trade"]


def say_forwarded(row: dict) -> None:
    """Purpose:  Say on a mail row that a forwarded vessel email waits for a user.
    Inputs:   row - the Mail dict of an update that is not linked; changed in place.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1 (it waits even when the vessel matches a trade)
    """
    # Forwards only.
    if is_forwarded(row["subject"], row["body"]):
        # Why it waits.
        row["unlinkedReason"] = FORWARDED


def with_candidates(rows: list[dict]) -> list[dict]:
    """Purpose:  Add the trades a user can pick from to every vessel update that is not linked.
    Inputs:   rows - Mail dicts of received emails.
    Output:   the same rows; "candidates" holds trade ids.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-1 (the candidate trades are shown in the unlinked list)
    """
    # Unlinked vessel updates by email id.
    waiting = {int(row["id"][3:]): row for row in filter(waits_for_trade, rows)}
    # A forwarded one says why it waits.
    list(map(say_forwarded, waiting.values()))
    # Their readings, oldest first so the newest one wins below.
    readings = list(Extraction.objects.filter(email_id__in=waiting).order_by("pk"))
    # Trades for all of them at once.
    found = candidates_of(readings)
    # On the row.
    for reading in readings:
        # As text, as every id on the screen.
        waiting[reading.email_id]["candidates"] = [str(pk) for pk in found[reading.pk]]
    # Same list.
    return rows


def upload_mails(items) -> list[dict]:
    """Purpose:  Several hand uploads in the Mail shape.
    Inputs:   items - stored files with no email, with uploaders joined.
    Output:   list of Mail dicts.
    Errors:   none.
    Security: none.
    Scope:    D12, D13
    """
    # Files as a list.
    items = list(items)
    # Reading kind and trade per file; a kept file has its own trade.
    readings = reading_trades("attachment_id", [item.pk for item in items])
    # Shapes.
    return [upload_mail(item, readings.get(item.pk, (kept_kind(item), item.trade_id))) for item in items]


def listed(rows, moment: str):
    """Purpose:  The newest rows of a box, and every older one that still waits for a trade.
    Inputs:   rows - queryset of received emails or hand uploads; moment - name of its time column.
    Output:   queryset, newest first. When more than WAITING_LIMIT wait, older ones show up as soon as a
              user links newer ones or marks them as not relevant.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S1-A01-1, Q-S3-A06-1 (nothing that waits for a user disappears)
    """
    # Newest first.
    ordered = rows.order_by(f"-{moment}", "-pk")
    # The newest ones, whatever their state.
    newest = list(ordered.values_list("pk", flat=True)[:BOX_LIMIT])
    # What waits; an LC plan belongs to no trade, so it never waits for one.
    waiting = Q(trade=None, not_relevant=False) & ~Q(**{PLAN_KIND[moment]: DocumentKind.LC_PLAN})
    # Those, and what waits.
    return ordered.filter(Q(pk__in=newest) | waiting)[:WAITING_LIMIT]


def all_mails() -> list[dict]:
    """Purpose:  Received emails, hand uploads and sent emails together, newest first.
    Inputs:   none.
    Output:   list of Mail dicts.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5; D12/D13; D17
    """
    # Received emails with their files.
    inbound = listed(InboundEmail.objects.prefetch_related("attachments"), "received_at")
    # Files a user uploaded by hand.
    uploads = listed(Attachment.objects.filter(email=None).select_related("uploaded_by"), "created_at")
    # Newest sent emails.
    sent = OutboundEmail.objects.order_by("-created_at", "-pk")[:BOX_LIMIT]
    # One list.
    rows = inbound_mails(inbound) + upload_mails(uploads) + list(map(outbound_mail, sent))
    # Newest first.
    return sorted(rows, key=lambda row: row["time"], reverse=True)
