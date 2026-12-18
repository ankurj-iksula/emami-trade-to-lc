"""Module: financing / which bank line a reply belongs to.
A reply is matched by its email thread, else by the RFQ reference in its subject. When Treasury links
it to a trade by hand, the line is the one of the sending bank on that trade. Never a guess.
Scope: BRD S4-W04, S4-D02, S4-A04; default Q-S4-A04-1 in docs/OPEN_QUESTIONS.md
"""

import re

from django.conf import settings
from django.db.models import Q

from apps.extraction import review
from apps.extraction.models import Extraction
from apps.financing.models import BankAllocation
from apps.financing.records import LIVE
from apps.mailbox.models import InboundEmail
from apps.mailbox.outbound import domain_of
from apps.trades.models import Trade

# Reference the server puts in every RFQ subject: RFQ-<trade id>-<bank id>-<request id>. RFQs sent
# before the request id was added carry the first two numbers only.
REFERENCE = re.compile(r"\bRFQ-(\d{1,9})-(\d{1,9})(?:-(\d{1,9}))?\b", re.IGNORECASE)
# A reference with its brackets, to take it out of a subject.
WRITTEN_REFERENCE = re.compile(r"\s*\[?\bRFQ-\d{1,9}-\d{1,9}(?:-\d{1,9})?\b\]?", re.IGNORECASE)
# Longest email subject.
SUBJECT_LIMIT = 500
# Reply and forward prefixes in front of a subject.
PREFIX = re.compile(r"^\s*(?:(?:re|aw|fw|fwd)\s*:\s*)+", re.IGNORECASE)


def with_reference(subject: str, line: BankAllocation) -> str:
    """Purpose:  Put the RFQ reference of a bank line into an RFQ subject.
    Inputs:   subject - the subject the user saw; line - the bank line the RFQ is for.
    Output:   the subject ending in this line's reference, once; any other reference is taken out, so two
              banks never share a subject.
    Errors:   none.
    Security: the reference holds record ids only.
    Scope:    BRD S4-A03, S4-A04; default Q-S4-A04-1
    """
    # Trade, bank and request together name one line.
    reference = f"[RFQ-{line.request.trade_id}-{line.bank_id}-{line.request_id}]"
    # The user's own words.
    words = WRITTEN_REFERENCE.sub("", subject).strip()
    # The reference is never cut off.
    return f"{words[: SUBJECT_LIMIT - len(reference) - 1]} {reference}".strip()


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
    Output:   the line, also one of a closed request, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-D02 (a reply links only to the request it answers); default Q-S4-A04-1
    """
    # The thread id of the reply.
    thread = email.conversation_id
    # Thread ids are only compared when there is one.
    if not thread:
        # No thread.
        return None
    # An earlier reply in the same thread; the reply itself is no proof.
    earlier = Q(reply_email__conversation_id=thread) & ~Q(reply_email=email)
    # A quote may hold an older reply than its line does.
    quoted = Q(quote__source_email__conversation_id=thread) & ~Q(quote__source_email=email)
    # Newest line of that thread, found through the RFQ itself or an earlier reply.
    return (
        BankAllocation.objects.filter(Q(rfq_conversation_id=thread) | earlier | quoted)
        .order_by("-pk")
        .first()
    )


def by_subject(subject: str) -> BankAllocation | None:
    """Purpose:  Find the line of an RFQ sent before references were added, by its whole subject.
    Inputs:   subject - the reply's subject.
    Output:   the line when exactly one fits, else None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-1
    """
    # A reply to the RFQ keeps the RFQ's subject.
    lines = BankAllocation.objects.filter(
        rfq_email__subject__iexact=base_subject(subject), request__status__in=LIVE
    )
    # Only an unambiguous match counts.
    return lines.first() if lines.count() == 1 else None


def by_reference(subject: str) -> BankAllocation | None:
    """Purpose:  Find the RFQ line from an RFQ reference in the subject.
    Inputs:   subject - the reply's subject.
    Output:   the line, or None. The request id in the reference decides; without one (older RFQs) the
              trade's live request does.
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
    # The named request, or any live one.
    which = {"request_id": int(match.group(3))} if match.group(3) else {"request__status__in": LIVE}
    # Line of that trade and bank.
    return BankAllocation.objects.filter(
        request__trade_id=int(match.group(1)), bank_id=int(match.group(2)), **which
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


def answers(line: BankAllocation | None, sender: str) -> bool:
    """Purpose:  Say whether a matched line may take a reply.
    Inputs:   line - the matched line, or None; sender - who sent the reply.
    Output:   True for a line of a live request when the reply comes from that bank's own domain.
    Errors:   none.
    Security: OWASP A04/A07 - see from_bank.
    Scope:    BRD S4-D02, S4-M04; default Q-S4-A04-1
    """
    # A reply to a closed request's RFQ is not a quote for the new one.
    return line is not None and line.request.status in LIVE and from_bank(sender, line.bank.rfq_email)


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
    # A file uploaded by hand.
    if email is None:
        # Nothing to match.
        return None
    # Thread first, then the reference, then the whole subject of an older RFQ.
    line = by_thread(email) or by_reference(email.subject) or by_subject(email.subject)
    # Anything else waits for Treasury.
    return line if answers(line, email.sender) else None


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
