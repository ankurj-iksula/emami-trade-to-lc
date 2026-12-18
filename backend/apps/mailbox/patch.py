"""Module: mailbox / one document's link, type and relevance.
Applies a MailPatch to an email or a file uploaded by hand: link it to a trade (or unlink it),
confirm the system's link, read it again as another type, or mark it not relevant. The document is
always kept (Q-S1-A01-1). The link and type changes themselves are in relink.py.
Scope: contract updateMail -> PATCH /api/mails/{id}; SOW steps 1-5 (unlinked list)
"""

from django.db import transaction

from apps.core.audit import record_action
from apps.core.errors import NotFound, ValidationFailed
from apps.core.roles import require_change
from apps.mailbox.links import kept_kind
from apps.mailbox.mails import KIND_TYPE, inbound_mails, upload_mails
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail
from apps.mailbox.relink import confirm_link, link_to, newest_reading, refuse_other_upload, reread_as
from apps.trades.steps import STEP_AREA

# Most digits a record id may have.
ID_MAX_DIGITS = 18
# Screen type to document kind; "lc" is not a kind an inbound email is read as.
TYPE_KIND = {
    screen: kind for kind, (screen, _step) in KIND_TYPE.items() if kind != DocumentKind.VESSEL_UPDATE
}
# Vessel updates keep their own screen type.
TYPE_KIND |= {"vu": DocumentKind.VESSEL_UPDATE, "other": DocumentKind.OTHER}
# A Q88 is read as a nomination, the kind that holds its fields.
TYPE_KIND |= {"q88": DocumentKind.VESSEL_NOMINATION}
# Keys a patch may carry.
PATCH_KEYS = frozenset({"trade", "type", "notRelevant", "confirmLink"})


def document_of(mail_id: str):
    """Purpose:  Load and lock the email or uploaded file a patch changes.
    Inputs:   mail_id - "in-<id>" for an email, "up-<id>" for a file uploaded by hand.
    Output:   the InboundEmail or Attachment, locked for the transaction.
    Errors:   NotFound for any other id.
    Security: OWASP A01 - same answer for a missing document and an id of another form.
    Scope:    PATCH /api/mails/{id}
    """
    # Prefix and number.
    prefix, _, number = mail_id.partition("-")
    # Rows of that prefix; only uploads have no email.
    rows = {"in": InboundEmail.objects, "up": Attachment.objects.filter(email=None)}.get(prefix)
    # The row, locked.
    found = (
        rows.select_for_update().filter(pk=int(number)).first()
        if rows is not None and number.isdigit() and len(number) <= ID_MAX_DIGITS
        else None
    )
    # Missing.
    if found is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Found.
    return found


def kind_of(document) -> str:
    """Purpose:  The document kind that decides who may change it.
    Inputs:   document - InboundEmail or Attachment.
    Output:   the kind; "" for a file that was never read.
    Errors:   none.
    Security: none.
    Scope:    PATCH /api/mails/{id}
    """
    # An email keeps its kind itself.
    if isinstance(document, InboundEmail):
        # As decided.
        return document.kind
    # An upload has the kind of its reading; a kept file its own.
    return getattr(newest_reading(document), "kind", "") or kept_kind(document)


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
        # Locked email or file.
        document = document_of(mail_id)
        # Right on the document's current step, and on the chosen type's step.
        for kind in (kind_of(document), TYPE_KIND.get(data.get("type"), "")):
            # Each check.
            require_kind_right(user, kind)
        # Each change in a fixed order.
        notes = apply_patch(document, data, user)
        # Save the row.
        document.save()
        # One audit row.
        record_action(user, "EMAIL_UPDATED", document, "; ".join(notes) or "No change")
    # Fresh shape.
    return shape_of(document)


def shape_of(document) -> dict:
    """Purpose:  The changed document as a fresh Mail row.
    Inputs:   document - InboundEmail or Attachment.
    Output:   the Mail dict.
    Errors:   none.
    Security: see mails.py.
    Scope:    PATCH /api/mails/{id}
    """
    # An email with its files.
    if isinstance(document, InboundEmail):
        # One row.
        return inbound_mails(InboundEmail.objects.prefetch_related("attachments").filter(pk=document.pk))[0]
    # An uploaded file with its uploader.
    return upload_mails(Attachment.objects.select_related("uploaded_by").filter(pk=document.pk))[0]


def apply_patch(document, data: dict, user) -> list[str]:
    """Purpose:  Apply the checked changes to one document; type first so a link uses the new reading.
    Inputs:   document - the locked email or file; data - checked body; user - who changes it.
    Output:   one audit sentence per change.
    Errors:   see relink.py.
    Security: rights were checked by the caller.
    Scope:    contract updateMail
    """
    # Type, then link.
    notes = [change_type(document, TYPE_KIND[data["type"]], user)] if "type" in data else []
    # Link or unlink.
    notes += [link_to(document, data["trade"], user)] if "trade" in data else []
    # Confirm the link.
    notes += [confirm_link(document)] if data.get("confirmLink") else []
    # Relevance mark.
    return notes + ([mark_relevance(document, data["notRelevant"])] if "notRelevant" in data else [])


def change_type(document, kind: str, user) -> str:
    """Purpose:  Read a document again as another type, when that type fits it.
    Inputs:   document - the locked email or file; kind - chosen kind; user - who chose.
    Output:   the audit note.
    Errors:   see relink.refuse_other_upload and relink.reread_as.
    Security: none.
    Scope:    contract MailPatch.type
    """
    # An upload always keeps a type.
    refuse_other_upload(document, kind)
    # Read again.
    return reread_as(document, kind, user)


def mark_relevance(document, not_relevant: bool) -> str:
    """Purpose:  Mark a document as not relevant, or relevant again. It is never deleted.
    Inputs:   document - the locked email or file; not_relevant - the mark.
    Output:   the audit note.
    Errors:   none.
    Security: keep data rather than delete.
    Scope:    contract MailPatch.notRelevant (Q-S1-A01-1, Q-S3-A06-1)
    """
    # The mark.
    document.not_relevant = not_relevant
    # Note.
    return "Marked not relevant" if not_relevant else "Marked relevant"
