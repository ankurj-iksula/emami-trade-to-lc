"""Module: mailbox / files kept without reading.
Some files a user uploads are kept for a trade as they are, with no fields read from them, for
example the marine insurance policy copy of an LC pack (S5-D08). A Q88 uploaded by hand is read as a
vessel nomination, the kind that holds the Q88 fields.
Scope: D12, D13; BRD S3-W03 (Q88 by hand), S5-D08 (policy copy)
"""

from apps.core.audit import record_action
from apps.core.errors import ValidationFailed
from apps.core.providers import file_store
from apps.core.storage import sha256_of
from apps.mailbox.mails import upload_mail
from apps.mailbox.models import Attachment, DocumentKind

# Kinds kept as they are, with the step whose change right they need.
KEPT_KINDS = {"insurance_policy": 5}
# Screen kinds read as another document kind.
READ_AS = {"q88": DocumentKind.VESSEL_NOMINATION}


def keep_upload(file: dict, trade, user) -> dict:
    """Purpose:  Store a file for a trade without reading it.
    Inputs:   file - checked upload parts; trade - the chosen trade; user - who uploaded.
    Output:   the Mail row of the stored file; its fileId can be attached to an LC pack.
    Errors:   ValidationFailed when no trade was chosen; UpstreamFailed when storage fails.
    Security: OWASP A01 - the file is served only to users who may view its trade; A09 audited.
    Scope:    S5-D08
    """
    # A kept file always belongs to a trade.
    if trade is None:
        # Plain message.
        raise ValidationFailed(code="UPLOAD_TRADE", message="Choose the trade this file belongs to.")
    # File row with its trade.
    item = Attachment.objects.create(
        filename=file["name"][:255],
        content_type=file["content_type"][:120],
        size_bytes=len(file["content"]),
        blob_path=file_store().save("uploads", file["name"], file["content"]),
        sha256=sha256_of(file["content"]),
        uploaded_by=user,
        trade=trade,
    )
    # History of the trade.
    record_action(user, "DOCUMENT_UPLOADED", trade, f"Uploaded {file['name'][:200]}")
    # Mail row; no reading kind.
    return upload_mail(item, ("", trade.pk))
