"""Module: lc / LC application and document tables.
One LC application per LC line, each with its generated document pack
(one file per active bank template, in Word and PDF when a converter is configured).
Scope: SOW step 5; defaults Q10, Q12, Q13, Q-S5-A02-1, Q-S5-A03-1, Q-S5-D08-1 in docs/OPEN_QUESTIONS.md
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.mailbox.models import OutboundEmail
from apps.masters.models import Bank, BankTemplate
from apps.plan.models import LCLine
from apps.trades.models import Trade


class LCApplication(TrackedModel):
    """Step 5: one LC draft for one LC line of a trade."""

    # The five Q13 statuses. Cancelled is kept here too, but the screens get it as a flag.
    class Status(models.TextChoices):
        """Where the LC application is."""

        # Being prepared; the user reviews and edits exceptional fields.
        DRAFT = "draft", "Draft"
        # Submitted for approval by a second user.
        SUBMITTED = "submitted", "Submitted for approval"
        # Approved; ready to download or email.
        APPROVED = "approved", "Approved"
        # The signed application was given to the bank; the LC line is locked (D32).
        GIVEN = "given", "Given to bank"
        # The bank issued the LC and the user recorded its number.
        ISSUED = "issued", "Issued"
        # Its line moved to another trade or needs no LC; kept, never deleted.
        CANCELLED = "cancelled", "Cancelled"

    # Trade the LC is for.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="lc_applications")
    # LC line of the plan; empty once the draft is cancelled.
    line = models.OneToOneField(
        LCLine, null=True, blank=True, on_delete=models.SET_NULL, related_name="lc_application"
    )
    # Issuing bank, kept even when the line goes.
    bank = models.ForeignKey(Bank, on_delete=models.PROTECT, related_name="lcs")
    # Quantity of the line, in metric tonnes; empty while not known.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # LC amount: quantity x price; empty while one of them is not known.
    amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    # LC currency.
    currency = models.CharField(max_length=3, default="USD")
    # Funding code from the approved quote.
    funding_code = models.CharField(max_length=80, blank=True)
    # Confirmation cost from the approved quote, percent per year.
    confirmation_pct = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    # Tenor of the line in days; 0 at sight.
    tenor_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Vessel of the line.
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
    # Email that carried a copy of the pack.
    sent_email = models.ForeignKey(OutboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # When the copy was emailed.
    sent_at = models.DateTimeField(null=True, blank=True)
    # Who emailed the copy.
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
    # Why the approver returned it, or why the system took it back to draft.
    return_reason = models.CharField(max_length=300, blank=True)
    # Why it was cancelled.
    cancel_reason = models.CharField(max_length=300, blank=True)
    # Application state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "lc_application"
        # Oldest first, so packs keep their order.
        ordering = ["created_at", "pk"]

    @property
    def name(self) -> str:
        """Purpose:  The name of the application in a message.
        Inputs:   none.
        Output:   the bank, with the LC line while it has one.
        Errors:   none.
        Security: none.
        Scope:    decision D33
        """
        # Bank and line.
        return f"{self.bank} ({self.line})" if self.line_id else str(self.bank)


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
