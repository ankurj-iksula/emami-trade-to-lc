"""Module: mailbox / email tables.
Inbound emails read from the shared trade mailbox, their attachments, and outbound emails sent from it.
Stores where each file lives (blob path) and its hash; never stores mailbox credentials.
Scope: SOW steps 1-5 (mail intake), D17 (outbound email)
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel


class DocumentKind(models.TextChoices):
    """What a trade email or document is about, decided by the classifier."""

    # Step 1.
    TRADE_CONFIRMATION = "trade_confirmation", "Trade Confirmation"
    # Step 2.
    SALES_CONTRACT = "sales_contract", "Sales Contract"
    # Step 3 nomination.
    VESSEL_NOMINATION = "vessel_nomination", "Vessel Nomination / Q88"
    # Step 3 follow-up.
    VESSEL_UPDATE = "vessel_update", "Discharge / ETA / ETD update"
    # Step 4 reply.
    BANK_QUOTE = "bank_quote", "Funding quote"
    # LC plan of finance as an Excel file (decision D31).
    LC_PLAN = "lc_plan", "LC plan"
    # Anything else in the mailbox.
    OTHER = "other", "Other"


class InboundEmail(TrackedModel):
    """One email read from the shared trade mailbox."""

    # Processing states of an email.
    class Status(models.TextChoices):
        """Where the email is in processing."""

        # Saved, not yet classified.
        RECEIVED = "received", "Received"
        # Kind decided; extraction queued.
        CLASSIFIED = "classified", "Classified"
        # Fields extracted and waiting for review.
        EXTRACTED = "extracted", "Extracted"
        # Linked to its business record.
        LINKED = "linked", "Linked"
        # Not a trade email; kept for the record.
        IGNORED = "ignored", "Ignored"
        # Processing failed; shown to the support team.
        FAILED = "failed", "Failed"

    # Graph message id; unique so the same email is never processed twice.
    graph_message_id = models.CharField(max_length=255, unique=True)
    # Graph conversation id, used to keep a thread together.
    conversation_id = models.CharField(max_length=255, blank=True, db_index=True)
    # Sender address.
    sender = models.EmailField()
    # Subject line.
    subject = models.CharField(max_length=500, blank=True)
    # Time the mailbox received it.
    received_at = models.DateTimeField(db_index=True)
    # Plain text body, used for extraction from the email itself.
    body_text = models.TextField(blank=True)
    # Kind decided by the classifier.
    kind = models.CharField(max_length=24, choices=DocumentKind.choices, blank=True, db_index=True)
    # Classifier confidence, 0 to 1.
    kind_confidence = models.FloatField(null=True, blank=True)
    # Trade the email was linked to by the reader; empty until linked.
    trade = models.ForeignKey(
        "trades.Trade", null=True, blank=True, on_delete=models.SET_NULL, related_name="inbound_emails"
    )
    # Processing state.
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    # Short reason when processing failed; no document text.
    failure_reason = models.CharField(max_length=300, blank=True)
    # A user confirmed or chose the trade link (Mail.linkState "confirmed").
    link_confirmed = models.BooleanField(default=False)
    # A user marked the email as not relevant; it stays stored (Q-S1-A01-1).
    not_relevant = models.BooleanField(default=False)
    # The email and its files are not in English, so they were not read (Q-P-M10-1).
    not_english = models.BooleanField(default=False)
    # Mail id of the earlier document this TC is a copy of, for example "in-12" (Q1).
    duplicate_of = models.CharField(max_length=20, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "mailbox_inbound_email"
        # Newest first in the inbox.
        ordering = ["-received_at"]


class Attachment(TrackedModel):
    """One file attached to an inbound email, or uploaded by hand when no email exists."""

    # Email it came with; empty for a manual upload.
    email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.CASCADE, related_name="attachments"
    )
    # File name as sent.
    filename = models.CharField(max_length=255)
    # MIME type as sent.
    content_type = models.CharField(max_length=120, blank=True)
    # Size in bytes.
    size_bytes = models.PositiveIntegerField(default=0)
    # Path in Blob Storage (or local media folder in development).
    blob_path = models.CharField(max_length=500)
    # SHA-256 of the content, used to spot duplicate documents.
    sha256 = models.CharField(max_length=64, db_index=True)
    # User who uploaded it by hand; empty for mailbox files.
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    # A user marked a hand-uploaded file as not relevant; it stays stored (Q-S3-A06-1).
    not_relevant = models.BooleanField(default=False)
    # Trade a hand-uploaded file belongs to, read or kept as it is (for example an insurance policy).
    trade = models.ForeignKey(
        "trades.Trade", null=True, blank=True, on_delete=models.SET_NULL, related_name="kept_files"
    )
    # What a file kept without reading is, for example "cost_statement"; empty for a file that is read.
    kept_as = models.CharField(max_length=24, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "mailbox_attachment"


class OutboundEmail(TrackedModel):
    """One email the application sends from the shared mailbox: an RFQ, an LC pack or a scheduled report."""

    # Sending states.
    class Status(models.TextChoices):
        """Where the outbound email is."""

        # Prepared and waiting for the user to send.
        DRAFT = "draft", "Draft"
        # Queued for the worker.
        QUEUED = "queued", "Queued"
        # Accepted by Graph.
        SENT = "sent", "Sent"
        # Graph refused or timed out after retries.
        FAILED = "failed", "Failed"

    # Why the email exists.
    class Purpose(models.TextChoices):
        """What the outbound email is for."""

        # Step 4 request for quotation.
        RFQ = "rfq", "Quote request to bank"
        # Funding quote request to finance.
        QUOTE_ASK = "quote_ask", "Quote request to finance"
        # Reminder to finance that a quote needs the go-ahead.
        GO_AHEAD = "go_ahead", "Go-ahead request to finance"
        # Step 5 LC pack.
        LC_PACK = "lc_pack", "LC pack to bank"
        # Step 6 scheduled report.
        REPORT = "report", "Scheduled report"

    # Purpose of the email.
    purpose = models.CharField(max_length=10, choices=Purpose.choices)
    # Trade the email belongs to; empty for scheduled reports.
    trade = models.ForeignKey(
        "trades.Trade", null=True, blank=True, on_delete=models.SET_NULL, related_name="outbound_emails"
    )
    # Recipient addresses, comma-separated; always taken from master data, never typed freely.
    to_addresses = models.CharField(max_length=1000)
    # Subject line.
    subject = models.CharField(max_length=500)
    # Body text.
    body_text = models.TextField()
    # Blob paths of files to attach, one per line.
    attachment_paths = models.TextField(blank=True)
    # Sending state.
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.DRAFT, db_index=True)
    # When Graph accepted it.
    sent_at = models.DateTimeField(null=True, blank=True)
    # User who pressed send; empty for scheduled reports.
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    # Short reason when sending failed.
    failure_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "mailbox_outbound_email"
        # Newest first.
        ordering = ["-created_at"]
