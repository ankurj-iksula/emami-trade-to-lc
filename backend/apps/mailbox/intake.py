"""Module: mailbox / mail intake service.
Reads new emails from the mail adapter, stores each email and its files once, and queues each new
email for processing. Running it twice never stores an email twice (unique Graph message id).
Scope: SOW steps 1-5 (system reads the defined mailbox)
"""

from datetime import UTC, datetime

from django.db import transaction

from apps.core.storage import sha256_of
from apps.core.text import storable
from apps.mailbox.messages import MailMessage
from apps.mailbox.models import Attachment, InboundEmail

# Start time used before any email has been stored.
EPOCH = datetime(2000, 1, 1, tzinfo=UTC)
# Largest attachment stored, in bytes (25 MB); larger files are skipped and noted.
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
# Longest mail id that is stored as it is.
ID_MAX = 255


def key_of(message_id: str) -> str:
    """Purpose:  The id an email is stored under.
    Inputs:   message_id - of the mail source.
    Output:   the same id, or its fingerprint when it is too long for the database.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1, PostgreSQL limits
    """
    # Ids of Microsoft Graph fit.
    return message_id if len(message_id) <= ID_MAX else sha256_of(message_id.encode())


class MailIntake:
    """Stores new mailbox emails and hands each one to the processing queue."""

    def __init__(self, client, store, enqueue) -> None:
        """Purpose:  Keep the collaborators.
        Inputs:   client - mail adapter; store - file store;
                  enqueue - function(email_id) that queues processing.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-5
        """
        # Where emails come from.
        self.client = client
        # Where files go.
        self.store = store
        # How processing is queued (django-q2 in the app, a list in tests).
        self.enqueue = enqueue

    def poll(self) -> int:
        """Purpose:  Read and store every email newer than the last stored one.
        Inputs:   none.
        Output:   number of new emails stored.
        Errors:   UpstreamFailed when the mail source fails; nothing is half-stored.
        Security: OWASP A10 - each email is stored in its own transaction.
        Scope:    SOW steps 1-5
        """
        # Newest email already stored.
        latest = InboundEmail.objects.order_by("-received_at").values_list("received_at", flat=True).first()
        # Ask the mail source for anything newer.
        messages = self.client.fetch_since(latest or EPOCH)
        # Store each one; None marks ones stored before.
        stored = [email for email in map(self.store_message, messages) if email is not None]
        # Queue each new email for processing, one job per email.
        list(map(self.enqueue, (email.pk for email in stored)))
        # Count for the job log.
        return len(stored)

    def store_message(self, message: MailMessage) -> InboundEmail | None:
        """Purpose:  Store one email and its files, unless it is already stored.
        Inputs:   message - the email read from the mail source.
        Output:   the new email row, or None when it was stored before.
        Errors:   none beyond database and storage errors.
        Security: file names are cleaned by the file store; oversize files are skipped.
        Scope:    SOW steps 1-5
        """
        # Id in the database.
        key = key_of(message.message_id)
        # Same email twice is ignored.
        if InboundEmail.objects.filter(graph_message_id=key).exists():
            # Already stored.
            return None
        # Email and its files together.
        with transaction.atomic():
            # The email row.
            email = InboundEmail.objects.create(
                graph_message_id=key,
                conversation_id=storable(message.conversation_id, 255),
                sender=storable(message.sender, 254),
                subject=storable(message.subject, 500),
                received_at=message.received_at,
                body_text=storable(message.body_text),
            )
            # One row and one stored file per attachment within the size limit.
            for item in (file for file in message.files if len(file.content) <= MAX_ATTACHMENT_BYTES):
                # Store and record.
                self.store_file(email, item)
        # New email.
        return email

    def store_file(self, email: InboundEmail, item) -> Attachment:
        """Purpose:  Store one attached file and record it against its email.
        Inputs:   email - the stored email; item - the MailFile.
        Output:   the attachment row.
        Errors:   none beyond database and storage errors.
        Security: path built by the file store from a hash.
        Scope:    SOW steps 1-5
        """
        # File into storage.
        path = self.store.save("attachments", item.name, item.content)
        # Attachment row.
        return Attachment.objects.create(
            email=email,
            filename=storable(item.name, 255),
            content_type=storable(item.content_type, 120),
            size_bytes=len(item.content),
            blob_path=path,
            sha256=sha256_of(item.content),
        )
