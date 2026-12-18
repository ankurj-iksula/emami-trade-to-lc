"""Module: financing / a funding quote that arrives by email or as a file.
The final quote email of finance is the go-ahead itself. A reply of a bank goes to the request it answers.
Scope: decisions D34, D35, D41, D43; BRD S4-A04, S4-D02
"""

import re
from itertools import chain

from django.db import transaction
from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.people import person_with
from apps.core.roles import Area
from apps.extraction.models import Extraction
from apps.financing import asks
from apps.financing.goahead import quote_of
from apps.financing.models import FundingQuote, QuoteRequest
from apps.financing.quote_match import compare, line_for
from apps.financing.quote_text import LINE_NAME, Block, from_reading, read_blocks
from apps.financing.terms import terms_of
from apps.mailbox.models import DocumentKind
from apps.plan import hooks
from apps.plan.lines import is_cad, is_locked, live_lines
from apps.plan.locks import lock_plan
from apps.plan.models import LCLine
from apps.plan.sources import is_ours
from apps.trades.models import Trade

# What makes a number a rate.
CLEAR_RATE = re.compile(r"%|\b(?:percent|bps?|SOFR|EURIBOR|SONIA|LIBOR)\b", re.IGNORECASE)
# The subject of a reply.
REPLY = re.compile(r"\s*(?:re|aw)\s*:", re.IGNORECASE)
# Rates that the sender only answered.
NOT_OWN = "The rates are in an older email below this one, not in the text of the sender."
# One quote with its line and what does not fit.
Match = tuple[LCLine, Block, list[str]]
# A second quote for the same line in one email.
TWICE = "The email has more than one quote for this LC line. The first one was used."


def read_block(extraction: Extraction) -> list[Block]:
    """Purpose:  The quote the document reader found.
    Inputs:   extraction.
    Output:   one block or none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Values in use with their confidence.
    fields = {item.key: (item.final_value, item.confidence) for item in extraction.fields.all()}
    # As a block.
    block = from_reading(fields)
    # With a rate only.
    return [block] if block else []


def labelled_blocks(email) -> list[Block]:
    """Purpose:  The quotes that an email has as labelled text.
    Inputs:   email - or None.
    Output:   blocks; none without an email.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # Its text.
    return read_blocks(email.body_text, email.sender) if email else []


def has_clear_rate(blocks: list[Block]) -> bool:
    """Purpose:  Say whether labelled text really has a rate, and not only a number.
    Inputs:   blocks - read from the text.
    Output:   True with a percentage, basis points or a base rate.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41
    """
    # Every part of every LC.
    parts = chain.from_iterable(block.parts.values() for block in blocks)
    # One is enough.
    return any(CLEAR_RATE.search(part["rate"]) for part in parts)


def recognise(email) -> str | None:
    """Purpose:  Recognise a quote without the AI: the answer of a bank to a request of the system, or a
              colleague's email with labelled rates.
    Inputs:   email - the stored email.
    Output:   the kind, or None.
    Errors:   none.
    Security: the kind gives no rights; the sender is checked when the quote is stored.
    Scope:    decisions D35, D41, D43
    """
    # A bank answers.
    is_answer = asks.answered_ask(email) is not None
    # Finance writes.
    is_final = is_ours(email.sender) and has_clear_rate(labelled_blocks(email))
    # Else the AI decides.
    return DocumentKind.BANK_QUOTE if is_answer or is_final else None


def name_by_subject(blocks: list[Block], subject: str) -> None:
    """Purpose:  Give a quote the line number of the subject.
    Inputs:   blocks; subject.
    Output:   none; changed in place only when there is one quote without a number.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # A line number in the subject.
    named = LINE_NAME.search(subject)
    # One quote without its own number.
    if named and [block.line_id for block in blocks] == [None]:
        # For that line.
        blocks[0].line_id = int(named.group(1))


def blocks_of(extraction: Extraction) -> list[Block]:
    """Purpose:  The quotes in an email or a file.
    Inputs:   extraction.
    Output:   blocks; the labelled text of an email first, else what the document reader found.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # Labelled lines, else the fields.
    blocks = labelled_blocks(extraction.email) or read_block(extraction)
    # A number in the subject.
    name_by_subject(blocks, getattr(extraction.email, "subject", ""))
    # All of them.
    return blocks


def narrowed_to(extraction: Extraction, trade: Trade | None) -> dict:
    """Purpose:  What limits the lines a quote can be for.
    Inputs:   extraction; trade - chosen by a user, or None.
    Output:   filter of the lines: a user's choice, or the request it answers; empty for no limit.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # A user knows it.
    if trade is not None:
        # Lines of the trade.
        return {"trade": trade}
    # The email thread.
    thread = getattr(extraction.email, "conversation_id", "")
    # A request of the system.
    asked = QuoteRequest.objects.filter(conversation_id=thread).first() if thread else None
    # Its lines.
    return {"pk__in": asked.line_ids} if asked else {}


def open_lines(limits: dict) -> list[LCLine]:
    """Purpose:  The lines a quote can be for.
    Inputs:   limits - filter.
    Output:   linked lines that the bank does not have and that need an LC.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # On a trade.
    lines = live_lines().filter(trade__isnull=False, **limits)
    # Open ones.
    return [line for line in lines if not is_locked(line) and not is_cad(line)]


def last_decision(quote: FundingQuote):
    """Purpose:  When a person decided on a quote last.
    Inputs:   quote.
    Output:   the latest of its arrival, a typed value and a go-ahead on the screen.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # A go-ahead by email is no decision of its own: a later final email replaces it.
    by_hand = quote.go_ahead_at if not quote.go_ahead_by_email else None
    # Typed values.
    typed = quote.updated_at if quote.entered_by_id else None
    # The latest one.
    return max(filter(None, (quote.received_at, by_hand, typed)))


def is_untouched(quote: FundingQuote) -> bool:
    """Purpose:  Say whether a quote is only what an email of a colleague said.
    Inputs:   quote.
    Output:   True when nobody decided on it.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # No go-ahead, given or waiting, and no typed value.
    is_open = not (quote.go_ahead_at or quote.final_by_id or quote.edits)
    # And not typed or chosen.
    return is_open and quote.source == FundingQuote.Source.EMAIL


def may_replace(quote: FundingQuote | None, received_at, is_final: bool) -> bool:
    """Purpose:  Say whether a quote that arrives takes the place of the one on a line.
    Inputs:   quote - on the line, or None; received_at - of the new one; is_final - sent by finance.
    Output:   True or False.
    Errors:   none.
    Security: OWASP A01 - an older email never wins, and a colleague never replaces what finance decided.
    Scope:    decision D41
    """
    # Nothing there.
    if quote is None:
        # Used.
        return True
    # Later than everything before, and from finance or over an untouched one.
    return received_at >= last_decision(quote) and (is_final or is_untouched(quote))


def note_unused(line: LCLine, quote: FundingQuote, extraction: Extraction, received_at) -> None:
    """Purpose:  Keep a quote that was not used in sight.
    Inputs:   line; quote - that stays; extraction; received_at - of the new one.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Only a later email is worth a look.
    if extraction.email and received_at >= quote.received_at:
        # Shown on the screen.
        quote.newer_email = extraction.email
        # Stored.
        quote.save(update_fields=["newer_email", "updated_at"])
    # History.
    record_action(None, "QUOTE_NOT_APPLIED", line, f"{line}: another quote arrived and was not used")


def values_of(block: Block, extraction: Extraction, doubts: list[str]) -> dict:
    """Purpose:  The stored values of a quote that arrived.
    Inputs:   block; extraction; doubts - what does not fit the line.
    Output:   columns of FundingQuote; everything a person did before is cleared.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # The email, if any.
    email = extraction.email
    # Every column that an earlier quote could have filled.
    return {
        "parts": block.parts,
        "valid_until": block.valid_until,
        "valid_confidence": block.valid_confidence,
        "funding_code": block.code,
        "doubts": doubts,
        "source": FundingQuote.Source.EMAIL,
        "source_email": email,
        "extraction": extraction,
        "received_at": email.received_at if email else timezone.now(),
        "edits": {},
        "entered_by": None,
        "newer_email": None,
        "go_ahead_by": None,
        "go_ahead_at": None,
        "go_ahead_by_email": False,
    }


def clear_documents(line: LCLine) -> None:
    """Purpose:  Remove the LC documents that were made with an earlier approved quote.
    Inputs:   line.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # What was removed.
    for sentence in hooks.run_resets(line, {hooks.Effect.QUOTE}, None):
        # History.
        record_action(None, "LINE_RESET", line, f"{line}: {sentence}")


def store(line: LCLine, block: Block, extraction: Extraction, doubts: list[str]) -> None:
    """Purpose:  Put a quote on its line, or note that it was not used.
    Inputs:   line; block; extraction; doubts - what does not fit.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - only an email of a user with the go-ahead right counts as the go-ahead.
    Scope:    decisions D34, D41
    """
    # The sender, when this person may give the go-ahead.
    finance = person_with(getattr(extraction.email, "sender", ""), Area.GO_AHEAD)
    # New and old values.
    values, old = values_of(block, extraction, doubts), quote_of(line)
    # The old one stays.
    if not may_replace(old, values["received_at"], finance is not None):
        # Kept in sight.
        note_unused(line, old, extraction, values["received_at"])
        # Done.
        return
    # Documents of a released quote.
    if old is not None and old.go_ahead_at:
        # Out of date.
        clear_documents(line)
    # The go-ahead counts for the line as it is now.
    values |= {"final_by": finance, "go_ahead_terms": terms_of(line) if finance else {}}
    # Stored.
    line.quote = FundingQuote.objects.update_or_create(line=line, defaults=values)[0]
    # History.
    record_action(None, "QUOTE_RECEIVED", line, f"{line}: the funding quote arrived")
    # Go-ahead by email, draft and steps.
    hooks.run_settled(line, finance)


def matched(blocks: list[Block], lines: list[LCLine], narrowed: bool) -> list[Match]:
    """Purpose:  Find the line of every quote.
    Inputs:   blocks; lines - open lines; narrowed - only lines that were asked for.
    Output:   (line, its first quote, what does not fit); a second quote for the same line is such a doubt.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # By line.
    found: dict[int, tuple] = {}
    # In the order of the email.
    for block in blocks:
        # Its line.
        line = line_for(block, lines, narrowed)
        # A second one.
        if line is not None and line.pk in found:
            # A person looks at it.
            found[line.pk][2].append(TWICE)
        # The first one.
        elif line is not None:
            # With its differences.
            found[line.pk] = (line, block, compare(block, line)[1])
    # In the same order.
    return list(found.values())


def reply_doubts(block: Block, extraction: Extraction) -> list[str]:
    """Purpose:  Say whether the sender only answered an email with rates.
    Inputs:   block; extraction.
    Output:   one sentence when a reply has no rate of its own, because it can be a question about the rates
              below; else none.
    Errors:   none.
    Security: OWASP A01 - a question to a bank must never count as the go-ahead.
    Scope:    decision D41
    """
    # A forwarded quote is sent on purpose; a reply is not always.
    is_reply = REPLY.match(getattr(extraction.email, "subject", "")) is not None
    # A person looks at it.
    return [NOT_OWN] if is_reply and block.is_below else []


def from_finance(extraction: Extraction, trade: Trade | None) -> LCLine | None:
    """Purpose:  Store the quotes of an email of the company.
    Inputs:   extraction; trade - chosen by a user, or None.
    Output:   the first line, or None when no quote found its line.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41
    """
    # Lines it can be for.
    limits = narrowed_to(extraction, trade)
    # Each quote with its line.
    found = matched(blocks_of(extraction), open_lines(limits), bool(limits))
    # Each one.
    for line, block, doubts in found:
        # Stored.
        store(line, block, extraction, doubts + reply_doubts(block, extraction))
    # The first line.
    return found[0][0] if found else None


def is_trusted(extraction: Extraction, trade: Trade | None) -> bool:
    """Purpose:  Say whether a quote may be used.
    Inputs:   extraction; trade - chosen by a user, or None.
    Output:   True for an upload, a user's choice or an email of the company.
    Errors:   none.
    Security: OWASP A01 - nobody outside the company can bring a quote.
    Scope:    decisions D34, D41, D42
    """
    # A user stands behind it.
    by_user = trade is not None or extraction.email is None
    # Or the company's own domain.
    return by_user or is_ours(extraction.email.sender)


@transaction.atomic
def on_bank_quote(extraction: Extraction, trade: Trade | None = None) -> LCLine | None:
    """Purpose:  Routing handler for a funding quote: a reply of a bank, or the quote of finance.
    Inputs:   extraction; trade - chosen by a user, or None.
    Output:   the line it went to, or None.
    Errors:   none.
    Security: OWASP A01 - see is_trusted and asks.asks_for.
    Scope:    decisions D34, D35, D41; BRD S4-A04
    """
    # Nobody else changes the lines now.
    lock_plan(*([trade.pk] if trade else []))
    # Requests it answers.
    asked = asks.asks_for(extraction)
    # A reply of a bank.
    if asked:
        # Kept with its request.
        return asks.store_reply(asked, blocks_of(extraction), extraction)
    # The quote of finance.
    line = from_finance(extraction, trade) if is_trusted(extraction, trade) else None
    # No line found.
    if line is None:
        # A person can link it.
        record_action(
            None, "QUOTE_UNLINKED", extraction, "A funding quote could not be matched to an LC line."
        )
    # The line.
    return line


def detach(extraction: Extraction, _user) -> None:
    """Purpose:  Take a quote email off its lines before it is linked elsewhere or gets another type.
    Inputs:   extraction; _user - not used.
    Output:   none.
    Errors:   InvalidTransition when finance gave the go-ahead for it.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Quotes of this email.
    quotes = FundingQuote.objects.filter(extraction=extraction)
    # Released.
    if quotes.filter(go_ahead_at__isnull=False).exists():
        # Plain message.
        refuse("Finance gave the go-ahead for this quote. Take it back first.", code="GO_AHEAD_GIVEN")
    # Corrected ones stay as typed values.
    quotes.exclude(edits={}).update(
        extraction=None, source_email=None, final_by=None, source=FundingQuote.Source.HAND
    )
    # The others go.
    quotes.filter(edits={}).delete()
    # Replies of banks.
    asks.forget_reply(extraction)
