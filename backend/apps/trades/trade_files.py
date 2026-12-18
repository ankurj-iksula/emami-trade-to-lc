"""Module: trades / stored documents and intake facts of a trade.
Builds the parts of the trade screen that come from the emails linked to the trade: the stored
documents list (each opens at /api/files/{id}), the broker's address, the time the TC arrived, the
contract status and the pending revision. File ids carry a prefix naming what they are:
"att-<pk>" for an email attachment and "eml-<pk>" for an email that has no attachment (its text).
Scope: BRD S1-D01, S1-W05, S2-D01, S2-W05; defaults Q1, Q5
"""

from django.utils import timezone

from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment, InboundEmail
from apps.trades import revision
from apps.trades.detail import register_card, register_section
from apps.trades.models import ReviewStatus, SalesContract, Trade

# Screen source by reader name.
SOURCE_OF_READER = {"pdf_text": "pdf", "document_intelligence": "pdf", "docx_local": "docx"}
# File name endings read as images.
IMAGE_ENDINGS = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
# Contract status by contract review status.
CONTRACT_STATUS = {ReviewStatus.CONFIRMED: "confirmed"}


def reading_of(email: InboundEmail) -> Extraction | None:
    """Purpose:  The newest reading of an email.
    Inputs:   email - the stored email.
    Output:   the Extraction, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-D01
    """
    # Newest first.
    return Extraction.objects.filter(email=email).order_by("-created_at", "-pk").first()


def extraction_state(reading: Extraction | None) -> str:
    """Purpose:  How much of a document could be read: read, partial or unreadable.
    Inputs:   reading - the reading, or None.
    Output:   the state word.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-D01; Q-S1-M01-1
    """
    # Nothing read.
    if reading is None:
        # The user types the terms.
        return "unreadable"
    # Count of fields with a value.
    found = reading.fields.exclude(extracted_value="").count()
    # None, some or all.
    return "unreadable" if found == 0 else ("partial" if found < reading.fields.count() else "read")


def source_of(attachment: Attachment | None, reading: Extraction | None) -> str:
    """Purpose:  Where a document's values were read from.
    Inputs:   attachment - the file, or None for an email with no file; reading - its reading.
    Output:   "pdf", "docx", "image", "upload" or "body".
    Errors:   none.
    Security: none.
    Scope:    BRD S1-D01
    """
    # Email text only.
    if attachment is None:
        # Body.
        return "body"
    # Images by name.
    if attachment.filename.lower().endswith(IMAGE_ENDINGS):
        # Image.
        return "image"
    # By the reader used, else a manual upload.
    return SOURCE_OF_READER.get(reading.reader if reading else "", "upload")


def doc_view(email: InboundEmail, attachment: Attachment | None) -> dict:
    """Purpose:  One stored document in the StoredDoc shape.
    Inputs:   email - the email; attachment - one of its files, or None for the email text.
    Output:   the StoredDoc dict.
    Errors:   none.
    Security: no storage path is exposed; files open only through /api/files/{id}.
    Scope:    BRD S1-D01, S1-W05
    """
    # Its reading.
    reading = reading_of(email)
    # Screen shape.
    return {
        "id": f"att-{attachment.pk}" if attachment else f"eml-{email.pk}",
        "kind": email.kind or "other",
        "fileName": attachment.filename if attachment else f"{email.subject[:80]}.txt",
        "source": source_of(attachment, reading),
        "scanned": bool(reading and reading.reader == "document_intelligence"),
        "extraction": extraction_state(reading),
        "receivedAt": email.received_at.isoformat(),
        "mailId": f"in-{email.pk}",
    }


def documents_of(trade: Trade, _user) -> dict:
    """Purpose:  Sections documents and pendingRevision of the trade screen.
    Inputs:   trade; _user - unused (the trade's own access check already ran).
    Output:   {"documents", "pendingRevision"}.
    Errors:   none.
    Security: only emails linked to this trade.
    Scope:    BRD S1-W05; defaults Q1, Q5
    """
    # Linked emails, oldest first, with their files.
    emails = trade.inbound_emails.order_by("received_at").prefetch_related("attachments")
    # One entry per file, or one for an email with no file.
    docs = [doc_view(email, file) for email in emails for file in (list(email.attachments.all()) or [None])]
    # Both parts.
    return {"documents": docs, "pendingRevision": revision.pending_of(trade)}


def intake_card(trade: Trade) -> dict:
    """Purpose:  List fields that come from the TC email and the contract.
    Inputs:   trade.
    Output:   {"brokerEmail", "receivedAt", "received" (date of the first email), "contractStatus",
              "waiting", "confirmedBy", "confirmedAt"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-W05, S2-D01
    """
    # First email of the trade (the TC, or the contract for a contract-only trade).
    first = trade.inbound_emails.order_by("received_at").first()
    # Newest contract.
    contract = SalesContract.objects.filter(trade=trade).order_by("-created_at", "-pk").first()
    # Plain values.
    return {
        "brokerEmail": first.sender if first else "",
        "receivedAt": first.received_at.isoformat() if first else None,
        "received": timezone.localdate(first.received_at if first else trade.created_at).isoformat(),
        "contractStatus": CONTRACT_STATUS.get(contract.status, "received") if contract else "awaited",
        "waiting": trade.step_notes.get("waiting"),
    } | confirmed_of(trade)


def confirmed_of(trade: Trade) -> dict:
    """Purpose:  Who confirmed the TC and when, once Step 1 is approved.
    Inputs:   trade.
    Output:   {"confirmedBy", "confirmedAt"}, both None until confirmed.
    Errors:   none.
    Security: the display name (the user name when none is set), never the email.
    Scope:    BRD S1-W05 (time to confirm)
    """
    # The confirmation, if any.
    record = getattr(trade, "confirmation", None)
    # Not confirmed yet.
    if record is None or record.status != ReviewStatus.CONFIRMED:
        # Empty pair.
        return {"confirmedBy": None, "confirmedAt": None}
    # Name and time of the confirmation.
    return {"confirmedBy": reviewer_name(record.extraction), "confirmedAt": record.updated_at.isoformat()}


def reviewer_name(reading: Extraction | None) -> str | None:
    """Purpose:  The display name of whoever closed a reading.
    Inputs:   reading - the reading, or None.
    Output:   the name (the user name when no display name is set), or None.
    Errors:   none.
    Security: never the email.
    Scope:    BRD S1-W05
    """
    # Who closed it.
    user = reading.reviewed_by if reading else None
    # Name or nothing.
    return (user.get_full_name() or user.username) if user else None


def register_trade_files() -> None:
    """Purpose:  Add the documents section and the intake card to the trade screen.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # Detail section.
    register_section(documents_of)
    # List card.
    register_card(intake_card)
