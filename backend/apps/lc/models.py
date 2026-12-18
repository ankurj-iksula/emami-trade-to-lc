"""Module: lc / LC application and document tables.
One LC application per approved bank allocation, each with its generated document pack
(one file per active bank template, in Word and PDF when a converter is configured).
Scope: SOW step 5; defaults Q10, Q12, Q13, Q-S5-A02-1, Q-S5-A03-1, Q-S5-D08-1 in docs/OPEN_QUESTIONS.md
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.financing.models import BankAllocation
from apps.mailbox.models import OutboundEmail
from apps.masters.models import Bank, BankTemplate
from apps.trades.models import Trade


class LCApplication(TrackedModel):
    """Step 5: one LC draft for one bank tranche of a trade."""

    # The five Q13 statuses. On hold and cancelled are kept here too, but the screens get them as flags
    # beside the status "draft" (packs.shown_state).
    class Status(models.TextChoices):
        """Where the LC application is."""

        # Being prepared; the user reviews and edits exceptional fields.
        DRAFT = "draft", "Draft"
        # Submitted for approval by a second user.
        SUBMITTED = "submitted", "Submitted for approval"
        # Approved; ready to download or email.
        APPROVED = "approved", "Approved"
        # Pack emailed to the bank.
        SENT = "sent", "Sent to bank"
        # The bank issued the LC and the user recorded its number.
        ISSUED = "issued", "Issued"
        # An earlier step was reopened; waits to be made again (Q-S5-A03-1).
        ON_HOLD = "onHold", "On hold"
        # Replaced by a new draft; kept, never deleted.
        CANCELLED = "cancelled", "Cancelled"

    # Trade the LC is for.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="lc_applications")
    # Approved bank tranche from Treasury; empty once the draft is cancelled.
    allocation = models.OneToOneField(
        BankAllocation, null=True, blank=True, on_delete=models.SET_NULL, related_name="lc_application"
    )
    # Issuing bank of the tranche, kept even when the allocation goes.
    bank = models.ForeignKey(Bank, on_delete=models.PROTECT, related_name="lcs")
    # Quantity of this tranche, in metric tonnes.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3)
    # LC amount for this tranche: quantity x contract price.
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    # LC currency.
    currency = models.CharField(max_length=3, default="USD")
    # Funding code from the approved quote.
    funding_code = models.CharField(max_length=80, blank=True)
    # Confirmation cost from the approved quote, percent per year.
    confirmation_pct = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    # Tenor from the approved quote, in days.
    tenor_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Vessel of the financing request the tranche belongs to.
    vessel_name = models.CharField(max_length=120, blank=True)
    # IMO number of that vessel (Q-S5-A04-2).
    vessel_imo = models.CharField(max_length=10, blank=True)
    # Latest shipment date in the contract (Q-S5-F11-1).
    latest_shipment_date = models.DateField(null=True, blank=True)
    # Declaration: LC expiry date entered by the user (Q-S5-F12-1).
    expiry_date = models.DateField(null=True, blank=True)
    # Declaration: the user confirmed the FEMA declaration (Q-S5-F17-1).
    fema_confirmed = models.BooleanField(default=False)
    # Declaration: other choices or values the bank's FEMA form asks for, as name: text (Q-S5-F17-1).
    fema_values = models.JSONField(default=dict, blank=True)
    # Declaration: OGL status set by the user (Q-S5-F18-1).
    ogl_status = models.CharField(max_length=120, blank=True)
    # Declaration: insurance value entered by the user (Q-S5-F19-1).
    insurance_value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    # Declaration: file id of the marine insurance policy copy, "att-<pk>" or "lcd-<pk>" (Q-S5-D08-1).
    policy_ref = models.CharField(max_length=20, blank=True)
    # SWIFT fields the user changed by hand, as field key: value.
    overrides = models.JSONField(default=dict, blank=True)
    # Source values used when the pack was generated, as field key: value.
    values = models.JSONField(default=dict, blank=True)
    # LC number given by the bank, entered after issue.
    lc_number = models.CharField(max_length=60, blank=True, db_index=True)
    # Issue date typed with the LC number.
    issued_on = models.DateField(null=True, blank=True)
    # Email that carried the pack.
    sent_email = models.ForeignKey(OutboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # When the emailPack command sent the pack to the bank.
    sent_at = models.DateTimeField(null=True, blank=True)
    # Who sent the pack to the bank.
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Why the last email to the bank failed; empty once it is sent again (Q13).
    send_failure = models.CharField(max_length=300, blank=True)
    # Who generated the documents (the preparer).
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When the documents were generated; empty when a later change made them out of date.
    generated_at = models.DateTimeField(null=True, blank=True)
    # Ids of the users who changed a field or a declaration of this pack; none of them approves it (Q10).
    editors = models.JSONField(default=list, blank=True)
    # Who submitted the pack for approval.
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When it was submitted.
    submitted_at = models.DateTimeField(null=True, blank=True)
    # Who approved or returned it (never the preparer, Q10).
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When it was approved or returned.
    decided_at = models.DateTimeField(null=True, blank=True)
    # Why the approver returned it.
    return_reason = models.CharField(max_length=300, blank=True)
    # Why it is on hold.
    hold_reason = models.CharField(max_length=300, blank=True)
    # Why it was cancelled.
    cancel_reason = models.CharField(max_length=300, blank=True)
    # Application state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "lc_application"
        # Oldest first, so packs keep the allocation order.
        ordering = ["created_at", "pk"]


class LCDocument(TrackedModel):
    """One generated file of an LC pack (Word or PDF), from one bank template; served as "lcd-<pk>"."""

    # File formats.
    class Format(models.TextChoices):
        """Word or PDF."""

        # Filled Word file.
        WORD = "docx", "Word"
        # PDF copy made by the converter.
        PDF = "pdf", "PDF"

    # Application the file belongs to.
    application = models.ForeignKey(LCApplication, on_delete=models.CASCADE, related_name="documents")
    # Template used; kept when the admin loads a newer one (Q-S5-A05-1).
    template = models.ForeignKey(BankTemplate, on_delete=models.PROTECT)
    # Word or PDF.
    file_format = models.CharField(max_length=4, choices=Format.choices)
    # File name shown to the user and used in the bank email.
    filename = models.CharField(max_length=255)
    # Stored path; never sent to the screen.
    path = models.CharField(max_length=500)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "lc_document"
        # Pack order follows the template order.
        ordering = ["application", "template__sequence", "pk"]
