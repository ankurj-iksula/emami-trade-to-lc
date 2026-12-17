"""Module: financing / financing request, allocation and quote tables.
Treasury splits the contract quantity across banks, the system sends RFQs, and each bank's reply
becomes a quote. The approved allocation, funding code and confirmation cost flow into the LC step.
Scope: SOW step 4
"""

from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.mailbox.models import InboundEmail, OutboundEmail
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
        # Treasury approved the final allocation.
        APPROVED = "approved", "Approved"

    # Trade being financed.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="financing_requests")
    # Approved vessel nomination it was created from.
    nomination = models.ForeignKey(
        VesselNomination, on_delete=models.PROTECT, related_name="financing_requests"
    )
    # Request state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ALLOCATION, db_index=True)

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
    # Margin or spread, in basis points.
    margin_bps = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    # Reference rate named by the bank, for example SOFR.
    reference_rate = models.CharField(max_length=40, blank=True)
    # Last day the quote is valid.
    valid_until = models.DateField(null=True, blank=True)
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
