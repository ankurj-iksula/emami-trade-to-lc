"""Module: financing / which bank line a reply belongs to.
A reply is matched by its email thread, else by the RFQ reference in its subject. When Treasury links
it to a trade by hand, the line is the one of the sending bank on that trade. Never a guess.
Scope: BRD S4-W04, S4-D02, S4-A04; default Q-S4-A04-1 in docs/OPEN_QUESTIONS.md
"""

import re

from django.conf import settings

from apps.extraction import review
from apps.extraction.models import Extraction
from apps.financing.models import BankAllocation, BankQuote
from apps.financing.records import LIVE
from apps.mailbox.models import InboundEmail
from apps.mailbox.outbound import domain_of
from apps.trades.models import Trade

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


def lines_on(trade: Trade) -> list[BankAllocation]:
    """Purpose:  The bank lines of a trade's live financing request.
    Inputs:   trade - the trade a user chose.
    Output:   its active lines with their banks.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-1
    """
    # Active lines of the live request.
    return list(
        BankAllocation.objects.filter(
            request__trade=trade, request__status__in=LIVE, active=True
        ).select_related("bank", "request")
    )


def names_bank(line: BankAllocation, extraction: Extraction) -> bool:
    """Purpose:  Say whether a reading names the bank of a line.
    Inputs:   line - the line; extraction - the reading.
    Output:   True when the bank name read is the bank's name or short name.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-1
    """
    # Bank name as read.
    named = review.values_of(extraction).get("bank_name", "").strip().lower()
    # Full or short name.
    return bool(named) and named in {line.bank.name.lower(), line.bank.short_name.lower()}


def is_trusted(sender: str) -> bool:
    """Purpose:  Say whether a reply was brought in by a colleague rather than sent from outside.
    Inputs:   sender - the sender address, or "" for an uploaded file.
    Output:   True for an upload or a forward from the company's own domain.
    Errors:   none.
    Security: OWASP A07 - company domain from the server settings only.
    Scope:    default Q-S4-A04-1
    """
    # No sender, or a company address.
    return not sender or domain_of(sender) == settings.COMPANY_MAIL_DOMAIN.lower()


def lines_for(sender: str, trade: Trade) -> list[BankAllocation]:
    """Purpose:  The bank lines of a trade that a sender may answer for.
    Inputs:   sender - the sender address, or "" for an uploaded file; trade - the chosen trade.
    Output:   every line for a colleague's file, else only the lines of the sending bank.
    Errors:   none.
    Security: OWASP A07 - an outside sender reaches only the bank on their own domain.
    Scope:    default Q-S4-A04-1
    """
    # Once for all lines.
    trusted = is_trusted(sender)
    # Lines that fit.
    return [line for line in lines_on(trade) if trusted or from_bank(sender, line.bank.rfq_email)]


def chosen_line(extraction: Extraction, trade: Trade) -> BankAllocation | None:
    """Purpose:  Find the bank line on the trade a user linked the reply to.
    Inputs:   extraction - the reading; trade - the chosen trade.
    Output:   the line, or None when no bank, or more than one, fits.
    Errors:   none.
    Security: OWASP A04/A07 - a reply from outside counts only from the bank's own domain; the bank name
              alone counts only for a file a user uploaded or an email a colleague forwarded.
    Scope:    default Q-S4-A04-1 (Treasury links what the system could not match)
    """
    # Sender, or nobody for an uploaded file.
    sender = getattr(extraction.email, "sender", "")
    # Lines that may fit.
    lines = lines_for(sender, trade)
    # One bank on the sender's domain is enough; otherwise the reading must name the bank.
    if is_trusted(sender) or len(lines) > 1:
        # Named in the reply.
        lines = [line for line in lines if names_bank(line, extraction)]
    # Only one bank may fit; no guessing between banks.
    return only(lines)


def only(lines: list[BankAllocation]) -> BankAllocation | None:
    """Purpose:  The one line in a list.
    Inputs:   lines - the lines that fit.
    Output:   the line, or None for no line or more than one.
    Errors:   none.
    Security: no guessing between banks.
    Scope:    default Q-S4-A04-1
    """
    # One line or nothing.
    return lines[0] if len(lines) == 1 else None
