"""Module: mailbox / one email's link, type and relevance.
Applies a MailPatch: link the email to a trade (or unlink it), confirm the system's link, read it
again as another type, or mark it not relevant. The email is always kept (Q-S1-A01-1).
Scope: contract updateMail -> PATCH /api/mails/{id}; SOW steps 1-5 (unlinked list)
"""

from django.db import transaction

from apps.core.audit import record_action
from apps.core.errors import InvalidTransition, NotFound, ValidationFailed
from apps.core.roles import require_change
from apps.extraction.routing import HANDLERS
from apps.mailbox.links import reading_trades
from apps.mailbox.mails import KIND_TYPE, inbound_mails
from apps.mailbox.models import DocumentKind, InboundEmail
from apps.mailbox.uploads import accepts_trade, chosen_trade, route_to
from apps.trades.steps import STEP_AREA

# Screen type to document kind; "q88" and "lc" are not kinds an inbound email is read as.
TYPE_KIND = {
    screen: kind for kind, (screen, _step) in KIND_TYPE.items() if kind != DocumentKind.VESSEL_UPDATE
}
# Vessel updates keep their own screen type.
TYPE_KIND |= {"vu": DocumentKind.VESSEL_UPDATE, "other": DocumentKind.OTHER}
# Keys a patch may carry.
PATCH_KEYS = frozenset({"trade", "type", "notRelevant", "confirmLink"})


def email_of(mail_id: str) -> InboundEmail:
    """Purpose:  Load and lock the received email a patch changes.
    Inputs:   mail_id - "in-<id>".
    Output:   the email, locked for the transaction.
    Errors:   NotFound for any other id.
    Security: OWASP A01 - same answer for a missing email and an id of another form.
    Scope:    PATCH /api/mails/{id}
    """
    # Number part of the id.
    number = mail_id[3:] if mail_id.startswith("in-") else ""
    # Email or nothing.
    email = (
        InboundEmail.objects.select_for_update().filter(pk=int(number)).first() if number.isdigit() else None
    )
    # Missing.
    if email is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Found.
    return email


def check_patch(body) -> dict:
    """Purpose:  Check the shape of a MailPatch.
    Inputs:   body - the request body.
    Output:   the body as a dict.
    Errors:   ValidationFailed for unknown keys, an unknown type or non-boolean flags.
    Security: OWASP A03 - fixed keys and values only.
    Scope:    PATCH /api/mails/{id}
    """
    # Object with known keys only.
    if not isinstance(body, dict) or not set(body) <= PATCH_KEYS:
        # Plain message.
        raise ValidationFailed(
            code="MAIL_PATCH", message="Send trade, type, notRelevant or confirmLink only."
        )
    # Type from the fixed list.
    if body.get("type", "tc") not in TYPE_KIND:
        # Plain message.
        raise ValidationFailed(code="MAIL_TYPE", message="Choose a document type from the list.")
    # Flags are true or false.
    check_flags(body)
    # Checked body.
    return body


def check_flags(body: dict) -> None:
    """Purpose:  Refuse flags that are not true or false.
    Inputs:   body - patch body.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 - type checked.
    Scope:    contract updateMail
    """
    # Each flag sent.
    if any(not isinstance(body.get(key, False), bool) for key in ("notRelevant", "confirmLink")):
        # Plain message.
        raise ValidationFailed(code="MAIL_FLAG", message="Send true or false.")


def require_kind_right(user, kind: str) -> None:
    """Purpose:  Stop a user who may not change the step an email's kind belongs to.
    Inputs:   user - the request user; kind - document kind.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - rights from roles.py; kinds with no step need only a step change right.
    Scope:    PATCH /api/mails/{id}
    """
    # Step of the kind.
    step = KIND_TYPE.get(kind, (None, None))[1]
    # Kinds with a step need that step's change right.
    if step is not None:
        # Check.
        require_change(user, STEP_AREA[step])


def reread_as(email: InboundEmail, kind: str) -> str:
    """Purpose:  Read an email again as the type a user chose and hand it to its step module.
    Inputs:   email - the locked email; kind - chosen document kind.
    Output:   the audit note.
    Errors:   UpstreamFailed when reading fails; whatever the step module raises.
    Security: the user's choice replaces the classifier's; the old reading is kept.
    Scope:    contract MailPatch.type (Q-S1-A01-1)
    """
    # Imported here to keep the jobs module out of URL loading.
    from apps.extraction.jobs import extraction_service  # noqa: PLC0415 - avoids import cycle at start-up

    # Chosen kind, fully certain.
    email.kind, email.kind_confidence, email.status = kind, 1.0, InboundEmail.Status.IGNORED
    # Not a trade document: kept, nothing to read.
    if kind != DocumentKind.OTHER:
        # Service with the configured adapters.
        service = extraction_service()
        # Fields for review.
        reading = service.extract(
            kind, service.email_text(email), {"email": email, "attachment": email.attachments.first()}
        )
        # Step module links it.
        email.status = (
            InboundEmail.Status.LINKED if route_to(reading, None) else InboundEmail.Status.EXTRACTED
        )
    # Note.
    return f"Type set to {email.get_kind_display()}"


def link_to(email: InboundEmail, value) -> str:
    """Purpose:  Link an email to the trade a user chose, or unlink it.
    Inputs:   email - the locked email; value - trade id, or None to unlink.
    Output:   the audit note.
    Errors:   ValidationFailed, NotFound for a bad trade id.
    Security: an unlinked reading goes to its module with the chosen trade, when the module takes one.
    Scope:    contract MailPatch.trade (unlinked list)
    """
    # Chosen trade, or None.
    trade = chosen_trade(value)
    # Link and its confirmation.
    email.trade, email.link_confirmed = trade, trade is not None
    # The newest reading, when it is still unlinked and its module takes a chosen trade.
    reading = open_reading(email) if trade else None
    # Hand it to its module with the trade.
    if reading is not None:
        # Module with the chosen trade.
        route_to(reading, trade)
    # Note.
    return f"Linked to trade {trade.pk}" if trade else "Link removed"


def open_reading(email: InboundEmail):
    """Purpose:  The email's newest reading when it may still be handed to its module with a trade.
    Inputs:   email - the locked email.
    Output:   the reading, or None when the email is linked, has no reading, or its module links by itself.
    Errors:   none.
    Security: a linked reading is never routed twice.
    Scope:    contract MailPatch.trade (unlinked list)
    """
    # Newest reading.
    reading = email.extractions.order_by("-pk").first()
    # Module of its kind.
    handler = HANDLERS.get(getattr(reading, "kind", ""))
    # Linked emails and modules without a trade parameter are left alone.
    usable = handler is not None and email.status != InboundEmail.Status.LINKED and accepts_trade(handler)
    # Reading or None.
    return reading if usable else None


def confirm_link(email: InboundEmail) -> str:
    """Purpose:  Confirm the trade link the system made.
    Inputs:   email - the locked email.
    Output:   the audit note.
    Errors:   InvalidTransition when the email has no link to confirm.
    Security: none.
    Scope:    contract MailPatch.confirmLink (Q-S3-F09-1)
    """
    # The chosen link, else the one the reading made.
    trade_id = email.trade_id or reading_trades("email_id", [email.pk]).get(email.pk, (None, None))[1]
    # Nothing to confirm.
    if trade_id is None:
        # Plain message.
        raise InvalidTransition(
            code="MAIL_NO_LINK", message="This email is not linked to a trade yet. Choose a trade."
        )
    # Confirmed link.
    email.trade_id, email.link_confirmed = trade_id, True
    # Note.
    return f"Link to trade {trade_id} confirmed"


def patch_mail(mail_id: str, body, user) -> dict:
    """Purpose:  Apply one MailPatch and answer with the updated Mail.
    Inputs:   mail_id - "in-<id>"; body - the MailPatch; user - who changes it.
    Output:   the Mail dict.
    Errors:   NotFound, ValidationFailed, AccessDenied, InvalidTransition, UpstreamFailed.
    Security: OWASP A01 change right of the old and the new kind's step; A09 one audit row.
    Scope:    PATCH /api/mails/{id}
    """
    # Checked body.
    data = check_patch(body)
    # Change, save and audit together.
    with transaction.atomic():
        # Locked email.
        email = email_of(mail_id)
        # Right on the email's current step, and on the chosen type's step.
        for kind in (email.kind, TYPE_KIND.get(data.get("type"), "")):
            # Each check.
            require_kind_right(user, kind)
        # Each change in a fixed order.
        notes = apply_patch(email, data)
        # Save the row.
        email.save()
        # One audit row.
        record_action(user, "EMAIL_UPDATED", email, "; ".join(notes) or "No change")
    # Fresh shape.
    return inbound_mails(InboundEmail.objects.prefetch_related("attachments").filter(pk=email.pk))[0]


def apply_patch(email: InboundEmail, data: dict) -> list[str]:
    """Purpose:  Apply the checked changes to one email; type first so a link uses the new reading.
    Inputs:   email - the locked email; data - checked body.
    Output:   one audit sentence per change.
    Errors:   see reread_as, link_to and confirm_link.
    Security: rights were checked by the caller.
    Scope:    contract updateMail
    """
    # Type, then link.
    notes = [reread_as(email, TYPE_KIND[data["type"]])] if "type" in data else []
    # Link or unlink.
    notes += [link_to(email, data["trade"])] if "trade" in data else []
    # Confirm the link.
    notes += [confirm_link(email)] if data.get("confirmLink") else []
    # Relevance mark.
    return notes + ([mark_relevance(email, data["notRelevant"])] if "notRelevant" in data else [])


def mark_relevance(email: InboundEmail, not_relevant: bool) -> str:
    """Purpose:  Mark an email as not relevant, or relevant again. It is never deleted.
    Inputs:   email - the locked email; not_relevant - the mark.
    Output:   the audit note.
    Errors:   none.
    Security: keep data rather than delete.
    Scope:    contract MailPatch.notRelevant (Q-S1-A01-1)
    """
    # The mark.
    email.not_relevant = not_relevant
    # Note.
    return "Marked not relevant" if not_relevant else "Marked relevant"
