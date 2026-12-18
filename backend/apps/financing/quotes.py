"""Module: financing / bank quote replies.
A bank's reply is read by the extraction pipeline and handed here. It is matched to its RFQ by the
email thread, else by the RFQ reference in the subject, else it is left unlinked for Treasury. Its
values are stored against that bank's line as a proposal Treasury confirms or edits.
Scope: SOW step 4, BRD S4-W04, S4-D02, S4-A04, S4-A08;
       defaults Q-S4-A04-1, Q-S4-A04-2, Q-S4-F08-1, Q-P-M17-1 in docs/OPEN_QUESTIONS.md
"""

from apps.core.audit import record_action
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.quote_checks import is_expired
from apps.financing.quote_links import chosen_line, match_line
from apps.financing.records import LOCKED, refresh_status
from apps.financing.terms import from_reading
from apps.trades.models import Trade


def on_bank_quote(extraction: Extraction, trade: Trade | None = None) -> FinancingRequest | None:
    """Purpose:  Routing handler for a bank reply: store its terms against the bank's line.
    Inputs:   extraction - the reading of the reply; trade - the trade a user linked it to, or None.
    Output:   the matched Financing Request (routing links the email to its trade), or None when
              the reply could not be matched.
    Errors:   none.
    Security: OWASP A09 - every outcome is written to the audit trail.
    Scope:    BRD S4-W04, S4-D02, S4-A04, S4-A08
    """
    # The line it answers.
    line = chosen_line(extraction, trade) if trade else match_line(extraction)
    # Not matched: Treasury links it or types the quote by hand.
    if line is None:
        # Visible in the audit trail.
        record_action(None, "QUOTE_UNLINKED", extraction, "A bank reply could not be matched to an RFQ.")
        # Nothing stored.
        return None
    # Not on another trade any more, when a user corrects the link.
    withdraw_elsewhere(line, extraction)
    # The bank answered, whether or not its values are used.
    note_reply(line, extraction)
    # Store it (a locked allocation keeps its values).
    store_quote(line, extraction)
    # The request; its trade gets the email.
    return line.request


def withdraw_elsewhere(line: BankAllocation, extraction: Extraction) -> None:
    """Purpose:  Take this reply's quote off the line it was stored on before, when the link was corrected.
    Inputs:   line - the line it belongs to; extraction - the reading of the reply.
    Output:   none.
    Errors:   none.
    Security: OWASP A04/A09 - a submitted or approved allocation, and values Treasury edited, stay; audited.
    Scope:    default Q-S4-A04-1
    """
    # Unedited quotes from the same reading on other open requests.
    wrong = (
        BankQuote.objects.filter(extraction=extraction, edits={})
        .exclude(allocation=line)
        .exclude(allocation__request__status__in=LOCKED)
        .select_related("allocation__request", "allocation__bank")
    )
    # Normally none or one.
    for quote in wrong:
        # Its request.
        request = quote.allocation.request
        # Taken off.
        quote.delete()
        # Request status follows.
        refresh_status(request)
        # Audit row.
        record_action(
            None,
            "QUOTE_WITHDRAWN",
            request,
            f"Quote from {quote.allocation.bank.name} moved to another trade.",
        )


def note_reply(line: BankAllocation, extraction: Extraction) -> None:
    """Purpose:  Keep the bank's newest reply on its line, also when its values are not used.
    Inputs:   line - the bank line; extraction - the reading of the reply.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A04; default Q-S4-A04-3
    """
    # The reply email; a file uploaded by hand has none.
    email = extraction.email
    # When it arrived.
    arrived = email.received_at if email else extraction.created_at
    # A corrected link takes the reply off the line it was on before.
    if email is not None:
        # Normally none.
        BankAllocation.objects.filter(reply_email=email).exclude(pk=line.pk).update(
            reply_email=None, reply_at=None
        )
    # An older reply never hides a newer one.
    if line.reply_at is None or arrived >= line.reply_at:
        # Newest reply.
        line.reply_email, line.reply_at = email, arrived
        # Only these two columns.
        line.save(update_fields=["reply_email", "reply_at", "updated_at"])


def keeps_hand_values(line: BankAllocation) -> bool:
    """Purpose:  Say whether a line's quote was typed or corrected by Treasury.
    Inputs:   line - the RFQ line.
    Output:   True when its quote has no reading (typed) or holds edits.
    Errors:   none.
    Security: OWASP A04 - a later email never silently overwrites a person's values.
    Scope:    BRD S4-A04
    """
    # The current quote, if any.
    quote = BankQuote.objects.filter(allocation=line).first()
    # Typed by hand, or edited.
    return quote is not None and (quote.extraction_id is None or bool(quote.edits))


def quantity_asked(line: BankAllocation):
    """Purpose:  The quantity a bank's reply is for.
    Inputs:   line - the bank line.
    Output:   the quantity of the newest RFQ, or the line's quantity when no RFQ was sent.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A06; default Q-S4-A06-2
    """
    # A split changed after the RFQ still shows as changed.
    return line.allocated_mt if line.rfq_mt is None else line.rfq_mt


def store_quote(line: BankAllocation, extraction: Extraction) -> BankQuote | None:
    """Purpose:  Store a reply's terms on a line, unless the allocation is submitted or approved.
    Inputs:   line - the matched line; extraction - the reading of the reply.
    Output:   the quote, or None when the allocation is locked or Treasury's values are kept.
    Errors:   none.
    Security: OWASP A04 - a locked allocation never changes on its own.
    Scope:    BRD S4-A04; defaults Q-S4-A04-2 (values are proposals), Q-S4-F08-1 (expired kept, flagged)
    """
    # The request.
    request = line.request
    # A locked allocation is not changed by a late reply.
    if request.status in LOCKED:
        # Recorded, not applied.
        record_action(
            None, "QUOTE_NOT_APPLIED", request, f"Quote from {line.bank.name} arrived after submission."
        )
        # Nothing stored.
        return None
    # A quote Treasury typed or corrected is never replaced by an email.
    if keeps_hand_values(line):
        # Recorded, not applied.
        record_action(
            None, "QUOTE_NOT_APPLIED", request, f"Quote from {line.bank.name} kept as Treasury entered it."
        )
        # Nothing stored.
        return None
    # Terms read from the reply; unreadable values stay empty.
    terms = from_reading(review.values_of(extraction))
    # A newer reply replaces the line's quote; the audit trail keeps the history.
    quote, _ = BankQuote.objects.update_or_create(
        allocation=line,
        defaults={**terms, "source_email": extraction.email, "extraction": extraction, "edits": {}}
        | {"status": BankQuote.Status.RECEIVED, "quoted_mt": quantity_asked(line)},
    )
    # Request status follows.
    refresh_status(request)
    # Audit row; an expired quote is flagged.
    late = " (its validity date has passed)" if is_expired(quote) else ""
    # One sentence.
    record_action(None, "QUOTE_RECEIVED", request, f"Quote received from {line.bank.name}{late}")
    # Stored.
    return quote
