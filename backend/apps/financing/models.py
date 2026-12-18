"""Module: financing / financing request, allocation and quote tables.
Treasury splits the contract quantity across banks, the system sends RFQs, and each bank's reply
becomes a quote. The approved allocation, funding code and confirmation cost flow into the LC step.
Scope: SOW step 4
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment, InboundEmail, OutboundEmail
from apps.masters.models import Bank
from apps.trades.models import Trade
from apps.vessels.models import VesselNomination


class FinancingRequest(TrackedModel):
    """Step 4: one financing request per contract and vessel combination."""

    # Request states.
    class Status(models.TextChoices):
        """Where the financing request is."""

        # Created on vessel approval; Treasury enters the allocation.
        ALLOCATION = "allocation", "Allocation pending"
        # RFQs sent; waiting for bank replies.
        RFQ_SENT = "rfq_sent", "RFQ sent"
        # At least one quote received.
        QUOTES_IN = "quotes_in", "Quotes received"
        # Submitted; waits for a second user to approve (Q-S4-A06-1).
        SUBMITTED = "submitted", "Submitted for approval"
        # Treasury approved the final allocation.
        APPROVED = "approved", "Approved"
        # Closed because the seller substituted the vessel; kept for the record (Q-S4-M04-1).
        SUBSTITUTED = "substituted", "Vessel substituted"

    # Trade being financed.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="financing_requests")
    # Approved vessel nomination it was created from.
    nomination = models.ForeignKey(
        VesselNomination, on_delete=models.PROTECT, related_name="financing_requests"
    )
    # Request state.
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ALLOCATION, db_index=True)
    # Contract quantity on this vessel in MT, when Treasury splits the contract over vessels; else empty.
    vessel_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # User who submitted the allocation for approval.
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # When it was submitted.
    submitted_at = models.DateTimeField(null=True, blank=True)
    # Second user who approved it.
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # When it was approved.
    approved_at = models.DateTimeField(null=True, blank=True)
    # Why the approver sent it back, shown until it is submitted again.
    return_reason = models.CharField(max_length=300, blank=True)
    # When it was closed because the vessel was replaced; empty while it is live.
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_request"
        # SOW assumption: one financing request per contract / vessel combination.
        constraints = [
            models.UniqueConstraint(fields=["trade", "nomination"], name="financing_one_per_vessel")
        ]


class BankAllocation(TrackedModel):
    """The quantity Treasury allocates to one bank inside a financing request."""

    # Request the allocation belongs to.
    request = models.ForeignKey(FinancingRequest, on_delete=models.CASCADE, related_name="allocations")
    # Bank chosen by Treasury.
    bank = models.ForeignKey(Bank, on_delete=models.PROTECT)
    # Quantity allocated, in metric tonnes.
    allocated_mt = models.DecimalField(max_digits=12, decimal_places=3)
    # RFQ email sent to this bank.
    rfq_email = models.ForeignKey(OutboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # Quantity named in the newest RFQ, to mark a later change of the split (Q-S4-A06-2).
    rfq_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # Conversation of the newest RFQ as the mail client gave it, to match the reply (Q-S4-A04-1).
    rfq_conversation_id = models.CharField(max_length=255, blank=True, db_index=True)
    # Newest reply of the bank, also when its values are not used (Q-S4-A04-3); empty for a hand upload.
    reply_email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When that reply arrived.
    reply_at = models.DateTimeField(null=True, blank=True)
    # The bank's confirmation cost statement, stored with its quote (Q-S4-D04-1).
    cost_statement = models.ForeignKey(
        Attachment, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # False once Treasury removed the bank; the line, its RFQ and its quote are kept for the record.
    active = models.BooleanField(default=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_allocation"
        # One allocation per bank per request.
        constraints = [
            models.UniqueConstraint(fields=["request", "bank"], name="financing_alloc_bank_unique")
        ]


class BankQuote(TrackedModel):
    """One bank's reply to the RFQ, parsed from its email and reviewed by Treasury."""

    # Quote states.
    class Status(models.TextChoices):
        """Where the quote is."""

        # Parsed from the reply; Treasury has not checked it.
        RECEIVED = "received", "Received"
        # Treasury accepted it (possibly after edits).
        ACCEPTED = "accepted", "Accepted"
        # Treasury declined it.
        DECLINED = "declined", "Declined"

    # Allocation the quote answers.
    allocation = models.OneToOneField(BankAllocation, on_delete=models.CASCADE, related_name="quote")
    # Funding code given by the bank.
    funding_code = models.CharField(max_length=80, blank=True)
    # Confirmation cost, percent per annum.
    confirmation_cost_pct = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    # Tenor in days.
    tenor_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Margin or spread, in percent (BRD S4-F06).
    margin_pct = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    # Reference rate named by the bank, for example SOFR.
    reference_rate = models.CharField(max_length=40, blank=True)
    # Last day the quote is valid.
    valid_until = models.DateField(null=True, blank=True)
    # Treasury's notes, for example a minimum charge or the bank's own wording (Q17, Q-S4-F04-1).
    remarks = models.CharField(max_length=500, blank=True)
    # Quantity the quote is for: the RFQ's, or the bank line's when Treasury typed it (Q-S4-A06-2).
    quoted_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # Currency the bank quoted in: an ISO code, or its own words when not known; empty when not stated.
    currency = models.CharField(max_length=20, blank=True)
    # Handling or minimum charge as the bank wrote it (Q17, Q-P-M21-1).
    charge_text = models.CharField(max_length=500, blank=True)
    # That charge in US dollars, recorded by Treasury as the bank confirmed it (Q-P-M21-1).
    charge_usd = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    # Treasury's edits per screen key: {"from": old value, "by": user name, "at": ISO time}.
    edits = models.JSONField(default=dict, blank=True)
    # Reply email.
    source_email = models.ForeignKey(InboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # Fields read from the reply.
    extraction = models.ForeignKey(Extraction, null=True, blank=True, on_delete=models.PROTECT)
    # Quote state.
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.RECEIVED)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_quote"
