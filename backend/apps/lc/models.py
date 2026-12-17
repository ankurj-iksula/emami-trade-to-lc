"""Module: lc / LC application and document tables.
One LC application per approved bank allocation, each with its generated document pack
(one file per active bank template, in Word and PDF).
Scope: SOW step 5
"""

from django.db import models

from apps.core.models import TrackedModel
from apps.financing.models import BankAllocation
from apps.mailbox.models import OutboundEmail
from apps.masters.models import BankTemplate
from apps.trades.models import Trade


class LCApplication(TrackedModel):
    """Step 5: one LC draft for one bank tranche of a trade."""

    # Application states.
    class Status(models.TextChoices):
        """Where the LC application is."""

        # Pack generated; the user reviews and edits exceptional fields.
        DRAFT = "draft", "Draft"
        # Submitted for approval.
        SUBMITTED = "submitted", "Submitted for approval"
        # Approved; ready to download or email.
        APPROVED = "approved", "Approved"
        # Sent back for changes.
        RETURNED = "returned", "Returned"
        # Pack emailed to the bank, or marked as handed over.
        SENT = "sent", "Sent to bank"

    # Trade the LC is for.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="lc_applications")
    # Approved bank tranche from Treasury.
    allocation = models.OneToOneField(BankAllocation, on_delete=models.PROTECT, related_name="lc_application")
    # Quantity of this tranche, in metric tonnes.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3)
    # LC amount for this tranche.
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    # LC currency.
    currency = models.CharField(max_length=3, default="USD")
    # Latest shipment date.
    latest_shipment_date = models.DateField(null=True, blank=True)
    # LC expiry date.
    expiry_date = models.DateField(null=True, blank=True)
    # Insurance value.
    insurance_value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    # FEMA declaration text.
    fema_declaration = models.TextField(blank=True)
    # OGL status.
    ogl_status = models.CharField(max_length=120, blank=True)
    # Fields the user changed by hand, as key: value lines, for the audit and the template.
    overrides = models.JSONField(default=dict, blank=True)
    # LC number given by the bank, entered after issue.
    lc_number = models.CharField(max_length=60, blank=True, db_index=True)
    # Email that carried the pack, when sent by email.
    sent_email = models.ForeignKey(OutboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # Application state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "lc_application"
        # Newest first.
        ordering = ["-created_at"]


class LCDocument(TrackedModel):
    """One generated document of an LC pack, from one bank template."""

    # Application the document belongs to.
    application = models.ForeignKey(LCApplication, on_delete=models.CASCADE, related_name="documents")
    # Template used.
    template = models.ForeignKey(BankTemplate, on_delete=models.PROTECT)
    # Blob path of the filled Word file.
    docx_path = models.CharField(max_length=500)
    # Blob path of the PDF copy; empty until conversion finishes.
    pdf_path = models.CharField(max_length=500, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "lc_document"
        # Pack order follows the template order.
        ordering = ["application", "template__sequence"]
