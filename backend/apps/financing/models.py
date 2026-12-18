"""Module: financing / tables of the funding quote.
The quote of one LC has up to three parts: confirmation, interim funding and RA funding. Each can come from a
different bank. An LC uses a quote only after the go-ahead of finance.
Scope: decisions D34, D35; BRD S4-F03 to S4-F08, S4-A03 to S4-A07
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment, InboundEmail, OutboundEmail
from apps.masters.models import Bank
from apps.plan.models import LCLine
from apps.trades.models import Trade


class FundingQuote(TrackedModel):
    """The final funding quote of one LC line."""

    class Source(models.TextChoices):
        """Where the values came from."""

        # Read from the email of finance.
        EMAIL = "email", "Email of finance"
        # Typed by finance.
        HAND = "hand", "Typed"
        # Chosen from the replies of banks.
        BANKS = "banks", "Chosen from bank replies"

    # Line the quote is for.
    line = models.OneToOneField(LCLine, on_delete=models.CASCADE, related_name="quote")
    # Part key (conf, interim, ra) to bank, rate, confidence and checked.
    parts = models.JSONField(default=dict, blank=True)
    # Last day the quote can be used.
    valid_until = models.DateField(null=True, blank=True)
    # How sure the last day was read, 0 to 100; 100 for a typed one.
    valid_confidence = models.PositiveSmallIntegerField(default=100)
    # What in the email does not fit the line, as sentences; a person clears them.
    doubts = models.JSONField(default=list, blank=True)
    # Funding code, when the bank gives one.
    funding_code = models.CharField(max_length=80, blank=True)
    # Where the values came from.
    source = models.CharField(max_length=5, choices=Source.choices, default=Source.HAND)
    # Email with the quote, and its reading.
    source_email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.SET_NULL, related_name="funding_quotes"
    )
    # The reading of that email or file.
    extraction = models.ForeignKey(
        Extraction, null=True, blank=True, on_delete=models.PROTECT, related_name="funding_quotes"
    )
    # When it arrived or was typed, and who typed it.
    received_at = models.DateTimeField()
    # Who typed or corrected it.
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Values a person changed after they were read, as key: value first read.
    edits = models.JSONField(default=dict, blank=True)
    # A later email of finance that was not used, because a person typed the values or gave the go-ahead.
    newer_email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Person of finance whose final email is the go-ahead, while it still waits for something (D41).
    final_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Go-ahead of finance: who and when.
    go_ahead_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # When.
    go_ahead_at = models.DateTimeField(null=True, blank=True)
    # Given by the final quote email itself, not on the screen.
    go_ahead_by_email = models.BooleanField(default=False)
    # Supplier, bank, amount, payment and commodity it was given for, see terms.terms_of.
    go_ahead_terms = models.JSONField(default=dict, blank=True)
    # The bank's confirmation cost statement.
    cost_statement = models.ForeignKey(
        Attachment, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_funding_quote"


class QuoteRequest(TrackedModel):
    """One email that asked finance for the funding quote of some lines."""

    # Trade of the lines.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="quote_requests")
    # The email.
    email = models.OneToOneField(OutboundEmail, on_delete=models.CASCADE, related_name="quote_request")
    # Email thread, to match the answer.
    conversation_id = models.CharField(max_length=255, blank=True, db_index=True)
    # Ids of the lines it asked for.
    line_ids = models.JSONField(default=list)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_quote_request"
        # Newest first.
        ordering = ["-pk"]


class BankAsk(TrackedModel):
    """One request to one bank for parts of a quote; used only while the setting is on (D35)."""

    # Line the request is for.
    line = models.ForeignKey(LCLine, on_delete=models.CASCADE, related_name="asks")
    # Bank that was asked.
    bank = models.ForeignKey(Bank, on_delete=models.PROTECT, related_name="+")
    # Part keys that were asked for.
    parts = models.JSONField(default=list)
    # The email finance saw and sent.
    email = models.ForeignKey(
        OutboundEmail, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Email thread, to match the reply.
    conversation_id = models.CharField(max_length=255, blank=True, db_index=True)
    # Part key to the rate the bank gave.
    reply = models.JSONField(default=dict, blank=True)
    # Validity the bank gave.
    reply_valid_until = models.DateField(null=True, blank=True)
    # The reply and its reading.
    reply_email = models.ForeignKey(
        InboundEmail, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # The reading of that email.
    reply_extraction = models.ForeignKey(
        Extraction, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When it arrived.
    reply_at = models.DateTimeField(null=True, blank=True)
    # True when the line changed after the request; the reply no longer fits.
    closed = models.BooleanField(default=False)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "financing_bank_ask"
        # Oldest first.
        ordering = ["pk"]
