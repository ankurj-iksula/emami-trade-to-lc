"""Module: financing / bank quote replies.
A bank's reply is read by the extraction pipeline and handed here. It is matched to its RFQ by the
email thread, else by the RFQ reference in the subject, else it is left unlinked for Treasury. Its
values are stored against that bank's line as a proposal Treasury confirms or edits.
Scope: SOW step 4, BRD S4-W04, S4-D02, S4-A04, S4-A08;
       defaults Q-S4-A04-1, Q-S4-A04-2, Q-S4-F08-1, Q-P-M17-1 in docs/OPEN_QUESTIONS.md
"""

import re

from apps.core.audit import record_action
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.financing.allocation import is_expired
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.records import LIVE, LOCKED, refresh_status
from apps.financing.terms import from_reading
from apps.mailbox.models import InboundEmail
from apps.mailbox.outbound import domain_of

# Reference an RFQ subject may carry: RFQ-<trade id>-<bank id>.
REFERENCE = re.compile(r"\bRFQ-(\d{1,9})-(\d{1,9})\b", re.IGNORECASE)
# Reply and forward prefixes in front of a subject.
PREFIX = re.compile(r"^\s*(?:(?:re|aw|fw|fwd)\s*:\s*)+", re.IGNORECASE)


def base_subject(subject: str) -> str:
    """Purpose:  A reply's subject without "RE:" or "FW:" prefixes.
    Inputs:   subject - the subject as received.
    Output:   the original subject.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-1
    """
    # Prefixes dropped, spaces trimmed.
    return PREFIX.sub("", subject or "").strip()


def by_thread(email: InboundEmail) -> BankAllocation | None:
    """Purpose:  Find the RFQ line a reply belongs to through its email thread.
    Inputs:   email - the reply.
    Output:   the line when exactly one fits, else None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-D02 (a reply links only to the request it answers); default Q-S4-A04-1
    """
    # An earlier reply in the same conversation already linked to a quote.
    earlier = BankQuote.objects.filter(source_email__conversation_id=email.conversation_id).exclude(
        source_email=email
    )
    # Thread ids are only compared when there is one.
    quote = earlier.select_related("allocation").first() if email.conversation_id else None
    # Same thread, same line.
    if quote is not None:
        # Found.
        return quote.allocation
    # A reply to the RFQ keeps the RFQ's subject.
    lines = BankAllocation.objects.filter(
        rfq_email__subject__iexact=base_subject(email.subject), request__status__in=LIVE
    )
    # Only an unambiguous match counts.
    return lines.first() if lines.count() == 1 else None


def by_reference(subject: str) -> BankAllocation | None:
    """Purpose:  Find the RFQ line from an RFQ reference in the subject.
    Inputs:   subject - the reply's subject.
    Output:   the line, or None.
    Errors:   none.
    Security: OWASP A03 - digits only from the subject.
    Scope:    default Q-S4-A04-1
    """
    # Reference, if any.
    match = REFERENCE.search(subject or "")
    # No reference.
    if match is None:
        # Not found.
        return None
    # Line of that trade and bank on a live request.
    return BankAllocation.objects.filter(
        request__trade_id=int(match.group(1)), bank_id=int(match.group(2)), request__status__in=LIVE
    ).first()


def match_line(extraction: Extraction) -> BankAllocation | None:
    """Purpose:  Find the RFQ line a bank reply answers.
    Inputs:   extraction - the reading of the reply.
    Output:   the line, or None when it cannot be matched (an upload has no email to match).
    Errors:   none.
    Security: none; no guessing by bank or amount.
    Scope:    default Q-S4-A04-1 (thread, then reference, then Treasury)
    """
    # The email it came in.
    email = extraction.email
    # Thread first, then the reference.
    line = (by_thread(email) or by_reference(email.subject)) if email is not None else None
    # Only a reply from the bank's own domain counts; anything else waits for Treasury.
    return line if line is not None and from_bank(email.sender, line.bank.rfq_email) else None


def from_bank(sender: str, bank_address: str) -> bool:
    """Purpose:  Say whether a reply comes from the same domain as the bank's RFQ address.
    Inputs:   sender - who sent the reply; bank_address - the RFQ address in the Bank Master.
    Output:   True when both domains are known and equal.
    Errors:   none.
    Security: OWASP A04/A07 - an outsider who guesses an RFQ reference cannot change a bank's quote.
    Scope:    BRD S4-A04
    """
    # Domain of the bank.
    domain = domain_of(bank_address)
    # Known and equal.
    return bool(domain) and domain_of(sender) == domain


def on_bank_quote(extraction: Extraction) -> FinancingRequest | None:
    """Purpose:  Routing handler for a bank reply: store its terms against the bank's line.
    Inputs:   extraction - the reading of the reply.
    Output:   the matched Financing Request (routing links the email to its trade), or None when
              the reply could not be matched.
    Errors:   none.
    Security: OWASP A09 - every outcome is written to the audit trail.
    Scope:    BRD S4-W04, S4-D02, S4-A04, S4-A08
    """
    # The line it answers.
    line = match_line(extraction)
    # Not matched: Treasury links it or types the quote by hand.
    if line is None:
        # Visible in the audit trail.
        record_action(None, "QUOTE_UNLINKED", extraction, "A bank reply could not be matched to an RFQ.")
        # Nothing stored.
        return None
    # Store it (a locked allocation keeps its values).
    store_quote(line, extraction)
    # The request; its trade gets the email.
    return line.request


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
        | {"status": BankQuote.Status.RECEIVED, "quoted_mt": line.allocated_mt},
    )
    # Request status follows.
    refresh_status(request)
    # Audit row; an expired quote is flagged.
    late = " (its validity date has passed)" if is_expired(quote) else ""
    # One sentence.
    record_action(None, "QUOTE_RECEIVED", request, f"Quote received from {line.bank.name}{late}")
    # Stored.
    return quote
