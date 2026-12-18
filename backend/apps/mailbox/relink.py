"""Module: mailbox / change the trade or the type of one stored document.
A user corrects what the system decided about an email or a file uploaded by hand. The earlier step
record is taken off its trade first, then the document's module gets the reading with the chosen
trade, so the trade's values always follow the link. Approved records refuse the move.
Scope: contract MailPatch.trade, type, confirmLink; defaults Q3, Q-S1-A01-1, Q-S3-A06-1, Q-S3-F09-1
"""

from apps.core.errors import InvalidTransition, ValidationFailed
from apps.extraction.models import Extraction
from apps.extraction.routing import DETACHERS, HANDLERS, trade_changed
from apps.extraction.service import SourceText
from apps.mailbox.links import reading_trades
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail
from apps.mailbox.uploads import accepts_trade, chosen_trade, route_to


def owner_field(document) -> str:
    """Purpose:  The reading column that points to a document.
    Inputs:   document - InboundEmail or Attachment.
    Output:   "email" or "attachment".
    Errors:   none.
    Security: one of two fixed names, never user input.
    Scope:    D12, D13
    """
    # Emails and uploads keep their readings in different columns.
    return "email" if isinstance(document, InboundEmail) else "attachment"


def newest_reading(document) -> Extraction | None:
    """Purpose:  The newest reading of a document, tied to the locked row in hand.
    Inputs:   document - the locked email or upload.
    Output:   the reading, or None when nothing was read.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Column of this kind of document.
    field = owner_field(document)
    # Newest first.
    reading = Extraction.objects.filter(**{field: document}).order_by("-pk").first()
    # The module must change the same row the caller saves.
    if reading is not None:
        # Same instance.
        setattr(reading, field, document)
    # Reading or None.
    return reading


def linked_trade(document) -> int | None:
    """Purpose:  The trade a document belongs to now.
    Inputs:   document - the email or upload.
    Output:   the trade id: its own link, else the one its reading made.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Readings of this document.
    found = reading_trades(f"{owner_field(document)}_id", [document.pk])
    # Own link first.
    return document.trade_id or found.get(document.pk, (None, None))[1]


def take_off(document, reading: Extraction | None, user) -> None:
    """Purpose:  Take a document off its trade: its step record first, then its own link.
    Inputs:   document - the locked email or upload; reading - its newest reading; user - who acts.
    Output:   none.
    Errors:   InvalidTransition from the step module when the record is approved.
    Security: OWASP A04 - an approved record is never moved.
    Scope:    defaults Q3, Q-S3-A06-1
    """
    # How its module undoes the record.
    detach = DETACHERS.get(getattr(reading, "kind", ""))
    # Only kinds that keep a record.
    if detach is not None:
        # Record undone, or refused.
        detach(reading, user)
    # Not linked any more.
    document.trade = None
    # Emails also drop the copy mark.
    if isinstance(document, InboundEmail):
        # No link to confirm and no copy.
        document.link_confirmed, document.duplicate_of = False, ""


def takes_trade(document, reading: Extraction | None) -> bool:
    """Purpose:  Say whether the reading goes to its module with the chosen trade.
    Inputs:   document - the email or upload; reading - its newest reading.
    Output:   True when the module takes a chosen trade and can undo its record, or never made one.
    Errors:   none.
    Security: a reading is never turned into a second record.
    Scope:    contract MailPatch.trade
    """
    # Module of its kind.
    handler = HANDLERS.get(getattr(reading, "kind", ""))
    # No module, or one that links by itself.
    if handler is None or not accepts_trade(handler):
        # Only the document's own link changes.
        return False
    # Undone before, or not linked yet.
    return reading.kind in DETACHERS or getattr(document, "status", "") != InboundEmail.Status.LINKED


def link_to(document, value, user) -> str:
    """Purpose:  Link a document to the trade a user chose, or unlink it.
    Inputs:   document - the locked email or upload; value - trade id, or None to unlink; user - who.
    Output:   the audit note.
    Errors:   ValidationFailed, NotFound for a bad trade id; InvalidTransition for an approved record.
    Security: the step record moves with the link, so no value stays on the wrong trade.
    Scope:    contract MailPatch.trade (unlinked list)
    """
    # Chosen trade, or None, and the reading.
    trade, reading = chosen_trade(value), newest_reading(document)
    # A kept file stays where it is.
    refuse_kept(document, reading)
    # The same trade again is only a confirmation.
    if trade is not None and linked_trade(document) == trade.pk:
        # Confirm it.
        return confirm_link(document)
    # Off the earlier trade.
    take_off(document, reading, user)
    # Unlinked: it waits in the list.
    if trade is None:
        # Note.
        return "Link removed"
    # The module makes its record on the chosen trade.
    if takes_trade(document, reading):
        # Hand it over.
        route_to(reading, trade)
        # Later steps follow.
        trade_changed(trade, user)
    # Linked by a user.
    mark_linked(document, trade)
    # Note.
    return f"Linked to trade {trade.pk}"


def refuse_kept(document, reading: Extraction | None) -> None:
    """Purpose:  Refuse to move a file that is kept for its trade without being read (a policy copy).
    Inputs:   document - the email or upload; reading - its newest reading, or None.
    Output:   none.
    Errors:   InvalidTransition.
    Security: none.
    Scope:    BRD S5-D08
    """
    # Uploads that were never read.
    if reading is None and isinstance(document, Attachment):
        # Plain sentence.
        raise InvalidTransition(code="FILE_KEPT", message="This file belongs to its trade and is not linked.")


def mark_linked(document, trade) -> None:
    """Purpose:  Store a trade a user chose on the document.
    Inputs:   document - the locked email or upload; trade - the trade.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    contract MailPatch.trade
    """
    # The link.
    document.trade = trade
    # Emails also keep who decided and their state.
    if isinstance(document, InboundEmail):
        # Chosen by a person.
        document.link_confirmed, document.status = True, InboundEmail.Status.LINKED


def confirm_link(document) -> str:
    """Purpose:  Confirm the trade link the system made.
    Inputs:   document - the locked email or upload.
    Output:   the audit note.
    Errors:   InvalidTransition when there is no link to confirm.
    Security: none.
    Scope:    contract MailPatch.confirmLink (Q-S3-F09-1)
    """
    # Its trade now.
    trade_id = linked_trade(document)
    # Nothing to confirm.
    if trade_id is None:
        # Plain message.
        raise InvalidTransition(
            code="MAIL_NO_LINK", message="This email is not linked to a trade yet. Choose a trade."
        )
    # The link.
    document.trade_id = trade_id
    # Emails keep that a person confirmed it.
    if isinstance(document, InboundEmail):
        # Confirmed.
        document.link_confirmed = True
    # Note.
    return f"Link to trade {trade_id} confirmed"


def text_of(service, document) -> SourceText:
    """Purpose:  The readable text of an email or an uploaded file.
    Inputs:   service - the extraction service; document - the email or upload.
    Output:   the text with its reader and pages.
    Errors:   none; an unreadable file gives empty text.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Emails: body and files.
    if isinstance(document, InboundEmail):
        # Through the service.
        return service.email_text(document)
    # One uploaded file.
    text, reader, pages = service.file_text(document)
    # Same shape.
    return SourceText(text, reader or "unreadable", pages)


def reread_as(document, kind: str, user) -> str:
    """Purpose:  Read a document again as the type a user chose and hand it to its step module.
    Inputs:   document - the locked email or upload; kind - chosen document kind; user - who chose.
    Output:   the audit note.
    Errors:   InvalidTransition for an approved record; UpstreamFailed when reading fails.
    Security: the user's choice replaces the classifier's; the old reading is kept.
    Scope:    contract MailPatch.type (Q-S1-A01-1)
    """
    # A trade a user chose stays the choice for the new type.
    trade = document.trade if getattr(document, "link_confirmed", True) else None
    # Off the trade the old type put it on.
    take_off(document, newest_reading(document), user)
    # Emails keep their type themselves.
    if isinstance(document, InboundEmail):
        # Chosen kind, fully certain.
        document.kind, document.kind_confidence = kind, 1.0
        # Until it is read below.
        document.status = InboundEmail.Status.IGNORED
    # Trade documents are read and linked.
    if kind != DocumentKind.OTHER:
        # Read as the new kind.
        read_again(document, kind, trade)
    # Note.
    return f"Type set to {DocumentKind(kind).label}"


def read_again(document, kind: str, trade) -> None:
    """Purpose:  Make a new reading of a document and let its module link it.
    Inputs:   document - the email or upload; kind - the kind to read; trade - a user's trade or None.
    Output:   none.
    Errors:   UpstreamFailed when the AI call fails.
    Security: none.
    Scope:    contract MailPatch.type
    """
    # Imported here to keep the jobs module out of URL loading.
    from apps.extraction.jobs import extraction_service  # noqa: PLC0415 - avoids import cycle at start-up

    # Service with the configured adapters.
    service = extraction_service()
    # Links of the new reading.
    links = links_of(document)
    # Fields for review.
    reading = service.extract(kind, text_of(service, document), links)
    # Module links it.
    linked = route_to(reading, trade)
    # Its trade.
    document.trade = linked or document.trade
    # Emails keep their state.
    if isinstance(document, InboundEmail):
        # Linked, or waiting for a user.
        document.status = InboundEmail.Status.LINKED if document.trade_id else InboundEmail.Status.EXTRACTED


def links_of(document) -> dict:
    """Purpose:  The columns that tie a reading to its document.
    Inputs:   document - the email or upload.
    Output:   {"attachment"} for an upload; {"email", "attachment"} (its first file) for an email.
    Errors:   none.
    Security: none.
    Scope:    contract MailPatch.type
    """
    # An upload is the file itself.
    if isinstance(document, Attachment):
        # One column.
        return {"attachment": document}
    # The email and its first file.
    return {"email": document, "attachment": document.attachments.first()}


def refuse_other_upload(document, kind: str) -> None:
    """Purpose:  Refuse the type "not identified" for a file a user uploaded by hand.
    Inputs:   document - the email or upload; kind - chosen kind.
    Output:   none.
    Errors:   ValidationFailed.
    Security: none.
    Scope:    D12, D13
    """
    # An upload always has a type; it can be marked not relevant.
    if isinstance(document, Attachment) and kind == DocumentKind.OTHER:
        # Plain message.
        raise ValidationFailed(code="MAIL_TYPE", message="Mark the file as not relevant instead.")
