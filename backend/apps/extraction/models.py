"""Module: extraction / extraction tables.
One extraction per document (email body or attachment), and one row per extracted field with its
confidence and the user's review decision. Business records copy confirmed values from here.
Scope: SOW steps 1-4 (extraction and review), D17 (scanned documents)
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail


class Extraction(TrackedModel):
    """The fields read from one document by the AI service."""

    # Extraction states.
    class Status(models.TextChoices):
        """Where the extraction is."""

        # Queued for the worker.
        PENDING = "pending", "Pending"
        # Fields ready for review.
        READY = "ready", "Ready for review"
        # User confirmed every field.
        CONFIRMED = "confirmed", "Confirmed"
        # User rejected the document.
        REJECTED = "rejected", "Rejected"
        # Reading or AI call failed.
        FAILED = "failed", "Failed"

    # Email the document came with.
    email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.CASCADE, related_name="extractions"
    )
    # Attachment read; empty when the fields came from the email body.
    attachment = models.ForeignKey(Attachment, null=True, blank=True, on_delete=models.CASCADE)
    # What the document is.
    kind = models.CharField(max_length=24, choices=DocumentKind.choices, db_index=True)
    # Processing state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    # How the text was read: pdf_text, document_intelligence or email_body.
    reader = models.CharField(max_length=32, blank=True)
    # AI deployment name used, for traceability.
    model_name = models.CharField(max_length=64, blank=True)
    # Average field confidence, 0 to 1.
    overall_confidence = models.FloatField(null=True, blank=True)
    # Number of pages read.
    page_count = models.PositiveSmallIntegerField(default=0)
    # Short reason when it failed; no document text.
    failure_reason = models.CharField(max_length=300, blank=True)
    # The document is not in English, so it was not read (Q-P-M10-1).
    not_english = models.BooleanField(default=False)
    # Who confirmed or rejected it.
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "extraction_extraction"
        # Newest first.
        ordering = ["-created_at"]


class ExtractedField(models.Model):
    """One field read from a document, with confidence and the user's line-level decision."""

    # Line-level review decisions shown in the validation grid.
    class Review(models.TextChoices):
        """The user's decision on one line."""

        # Not looked at yet.
        PENDING = "pending", "Pending"
        # Accepted as read.
        APPROVED = "approved", "Approved"
        # Accepted after the user changed the value.
        EDITED = "edited", "Edited"
        # Wrong and not to be used.
        REJECTED = "rejected", "Rejected"

    # Extraction the field belongs to.
    extraction = models.ForeignKey(Extraction, on_delete=models.CASCADE, related_name="fields")
    # Stable field key, for example contract_no.
    key = models.CharField(max_length=64)
    # Label shown on screen, for example Contract No.
    label = models.CharField(max_length=120)
    # Group on screen: Reference, Parties, Commercial, Logistics, Finance, Legal.
    group = models.CharField(max_length=40, blank=True)
    # Display order.
    position = models.PositiveSmallIntegerField(default=0)
    # Value as read by the AI service.
    extracted_value = models.TextField(blank=True)
    # Value after the user's edit; empty when not edited.
    edited_value = models.TextField(blank=True)
    # AI confidence, 0 to 1.
    confidence = models.FloatField(default=0)
    # Where on the page it was found, for example "page 1".
    source_hint = models.CharField(max_length=120, blank=True)
    # Line-level decision.
    review = models.CharField(max_length=10, choices=Review.choices, default=Review.PENDING)
    # Value the email body gives when it differs from the attached file; the file value is used
    # until the user picks one (default Q2). Empty when they agree or only one source exists.
    body_value = models.TextField(blank=True)
    # The value was worked out from the text, not read as it is (Q-S1-F05-1); a user must confirm it.
    worked = models.BooleanField(default=False)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "extraction_field"
        # Screen order.
        ordering = ["extraction", "position"]
        # One row per key per extraction.
        constraints = [
            models.UniqueConstraint(fields=["extraction", "key"], name="extraction_field_key_unique")
        ]

    @property
    def final_value(self) -> str:
        """Purpose:  The value to use downstream: the edited value when there is one.
        Inputs:   none.
        Output:   the edited value, or the extracted value.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-4
        """
        # An edit wins over the reading, also when the user cleared a wrong value.
        edited = self.edited_value or self.review == self.Review.EDITED
        # Edit, or as read.
        return self.edited_value if edited else self.extracted_value
