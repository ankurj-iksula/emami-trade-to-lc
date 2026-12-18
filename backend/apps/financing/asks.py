"""Module: financing / asking the banks for a quote from the system.
Finance chooses the lines, the bank and the parts, sees the email and sends it. Nothing goes out by itself.
On by default; with the setting off, finance gets the quotes itself.
Scope: decisions D35, D43; BRD S4-A03, S4-A04
"""

import re
from dataclasses import replace

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.core.values import as_dict, record_id
from apps.extraction.models import Extraction
from apps.financing.entry import open_line
from apps.financing.goahead import quote_of
from apps.financing.mail import draft_of
from apps.financing.models import BankAsk, FundingQuote
from apps.financing.parts import PARTS, new_part
from apps.financing.quote_match import compare
from apps.financing.quote_text import Block
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.mailbox.outbound import domain_of
from apps.masters.models import Bank, setting
from apps.plan import hooks
from apps.plan.lines import line_named, missing_of
from apps.plan.models import LCLine
from apps.trades.models import Trade

# Setting that turns this off with "no".
SETTING = "ask_banks"
# Reference in the subject, to find the request a bank answers.
REFERENCE = re.compile(r"\s*\[ASK-(\d{1,12})\]", re.IGNORECASE)
# Room for the reference in a subject, and most lines in one email.
SUBJECT_MAX, LINES_MAX = 480, 20


def is_on() -> bool:
    """Purpose:  Say whether the system asks banks.
    Inputs:   none.
    Output:   True unless an administrator switched it off.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # On from the start.
    return setting(SETTING) != "no"


def must_be_on() -> None:
    """Purpose:  Stop a bank request while the setting is off.
    Inputs:   none.
    Output:   none.
    Errors:   InvalidTransition ASK_BANKS_OFF.
    Security: none.
    Scope:    decision D35
    """
    # Off.
    if not is_on():
        # Plain message.
        refuse(
            "Finance gets the quote itself. Asking banks from the system is switched off.",
            code="ASK_BANKS_OFF",
        )


def parts_of(body: dict) -> list[str]:
    """Purpose:  The parts a bank is asked for.
    Inputs:   body - with parts.
    Output:   part keys in their usual order.
    Errors:   ValidationFailed for an empty list or an unknown part.
    Security: none.
    Scope:    decision D35
    """
    # A list only.
    sent = body["parts"] if isinstance(body["parts"], list) else []
    # Known ones.
    parts = [key for key in PARTS if key in sent]
    # None, or one that is not known.
    if len(parts) != max(len(sent), 1):
        # Plain message.
        raise ValidationFailed(code="ASK_PARTS", message="Choose what to ask the bank for.")
    # In order.
    return parts


def ready_line(trade: Trade, item) -> LCLine:
    """Purpose:  One line a bank can be asked for.
    Inputs:   trade; item - id as sent.
    Output:   the line.
    Errors:   InvalidTransition when it is locked, CAD, released or not complete.
    Security: none.
    Scope:    decision D35
    """
    # An open line.
    line = open_line(trade, {"line": item})
    # What is missing.
    missing = ", ".join(missing_of(line))
    # Not complete.
    if missing:
        # Their names.
        refuse(f"{line} is not complete. Missing: {missing}.", code="ASK_NOT_READY")
    # Ready.
    return line


def lines_to_ask(trade: Trade, sent) -> list[LCLine]:
    """Purpose:  The lines of one request.
    Inputs:   trade; sent - ids.
    Output:   lines, each once.
    Errors:   ValidationFailed for a wrong list; see ready_line.
    Security: none.
    Scope:    decision D35
    """
    # A short list of ids.
    if not isinstance(sent, list) or not 0 < len(sent) <= LINES_MAX:
        # Plain message.
        raise ValidationFailed(code="LINES_INVALID", message="Choose the LC lines to ask the bank for.")
    # Each one.
    return [ready_line(trade, item) for item in dict.fromkeys(map(str, sent))]


def bank_to_ask(value) -> Bank:
    """Purpose:  The bank of a request.
    Inputs:   value - id as sent.
    Output:   the active bank.
    Errors:   ValidationFailed.
    Security: none.
    Scope:    decision D35
    """
    # By id.
    bank = Bank.objects.filter(pk=record_id(value), is_active=True).first()
    # Not in the master.
    if bank is None:
        # Plain message.
        raise ValidationFailed(code="BANK_INVALID", message="Choose a bank of the Bank Master.")
    # Found.
    return bank


def send(asks: list[BankAsk], draft, user) -> None:
    """Purpose:  Queue one email for the requests of several lines.
    Inputs:   asks - stored requests; draft - the email; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # The first request is the reference.
    subject = f"{REFERENCE.sub('', draft.subject)[:SUBJECT_MAX]} [ASK-{asks[0].pk}]"
    # Into the outbox.
    email = outbound.queue(replace(draft, subject=subject), user)
    # The same email for each line.
    BankAsk.objects.filter(pk__in=[ask.pk for ask in asks]).update(email=email)


def ask_bank(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command askBank: send the request that finance saw to one bank.
    Inputs:   trade; body - {lines, bank, parts, email}; user - of finance.
    Output:   sentence for the history.
    Errors:   InvalidTransition, ValidationFailed, NotFound.
    Security: OWASP A04 - only to the bank's address in the master; nothing goes out without a person.
    Scope:    decision D35; BRD S4-A03
    """
    # Allowed.
    must_be_on()
    # Lines and bank.
    lines, bank = lines_to_ask(trade, body["lines"]), bank_to_ask(body["bank"])
    # Email and parts.
    draft, parts = draft_of(body["email"], bank, trade), parts_of(body)
    # One request for each line.
    asks = [BankAsk.objects.create(line=line, bank=bank, parts=parts) for line in lines]
    # One email.
    send(asks, draft, user)
    # History of each line.
    for line in lines:
        # Who was asked.
        record_action(user, "BANK_ASKED", line, f"{line}: asked {bank} for a quote")
    # For the history.
    return f"Asked {bank} for the quote of {', '.join(map(str, lines))}"


def note_thread(email: OutboundEmail, conversation: str) -> None:
    """Purpose:  Hook: keep the email thread of a sent request.
    Inputs:   email; conversation - id of the thread.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # All requests of the email.
    BankAsk.objects.filter(email=email).update(conversation_id=conversation[:255])


def first_ask(email) -> BankAsk | None:
    """Purpose:  The request an email names in its subject, or the newest one of its thread.
    Inputs:   email - received.
    Output:   the request or None.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Open requests.
    waiting = BankAsk.objects.filter(closed=False, line__given_on__isnull=True).select_related("bank")
    # By the reference.
    named = REFERENCE.search(email.subject)
    # By the thread.
    thread = waiting.exclude(conversation_id="").filter(conversation_id=email.conversation_id)
    # The reference first.
    return waiting.filter(pk=int(named.group(1)) if named else 0).first() or thread.order_by("-pk").first()


def answered_ask(email) -> BankAsk | None:
    """Purpose:  The request an email answers.
    Inputs:   email - received.
    Output:   the request, or None when the sender is not of the bank's domain.
    Errors:   none.
    Security: OWASP A01 - the reference alone is not enough.
    Scope:    decisions D35, D41, D43
    """
    # By reference or thread.
    ask = first_ask(email)
    # Sent by that bank.
    is_known = ask is not None and domain_of(email.sender) == domain_of(ask.bank.rfq_email)
    # Its request.
    return ask if is_known else None


def asks_for(extraction: Extraction) -> list[BankAsk]:
    """Purpose:  The requests that an email answers.
    Inputs:   extraction.
    Output:   one for each line of the request; empty when it answers none.
    Errors:   none.
    Security: OWASP A01 - see answered_ask.
    Scope:    decisions D35, D41, D43
    """
    # The first one.
    ask = answered_ask(extraction.email) if extraction.email else None
    # None, or one without an email.
    if ask is None or ask.email_id is None:
        # Nothing.
        return []
    # Every line of the same email.
    same = BankAsk.objects.filter(email=ask.email_id, closed=False)
    # With their lines.
    return list(same.select_related("bank", "line__trade").order_by("pk"))


def may_be_for(block: Block, line: LCLine) -> bool:
    """Purpose:  Say whether rates without a line number can be for a line.
    Inputs:   block; line.
    Output:   True when nothing contradicts it.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # No number and no difference.
    return block.line_id is None and not compare(block, line)[1]


def block_for(line: LCLine, blocks: list[Block]) -> Block | None:
    """Purpose:  The rates of a reply that are for one line.
    Inputs:   line; blocks - of the reply.
    Output:   the block that names the line, else the one that does not contradict it; None when that is not
              clear.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # By its number, else without a contradiction.
    by_number = next((block for block in blocks if block.line_id == line.pk), None)
    # Those that may be for it.
    fitting = list(filter(lambda block: may_be_for(block, line), blocks))
    # Not a guess.
    return by_number or (fitting[0] if len(fitting) == 1 else None)


def names_others(line: LCLine, blocks: list[Block]) -> bool:
    """Purpose:  Say whether a reply is only about other lines of the request.
    Inputs:   line; blocks - of the reply.
    Output:   True when it names lines, but not this one.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D35, D43
    """
    # Every rate names a line.
    return bool(blocks) and block_for(line, blocks) is None and all(block.line_id for block in blocks)


def note_reply(ask: BankAsk, found: Block | None, extraction: Extraction) -> None:
    """Purpose:  Keep the reply of a bank with one request.
    Inputs:   ask; found - its rates, None when they are not clear; extraction.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D35, D43
    """
    # Without rates when they are not clear.
    block = found or Block()
    # Rates of the parts that were asked for.
    ask.reply = {key: block.parts[key]["rate"] for key in ask.parts if key in block.parts}
    # Last day and time.
    ask.reply_valid_until, ask.reply_at = block.valid_until, extraction.email.received_at
    # Where it came from.
    ask.reply_email, ask.reply_extraction = extraction.email, extraction
    # Keep it.
    ask.save()
    # Audit trail.
    record_action(None, "BANK_REPLIED", ask.line, f"{ask.line}: {ask.bank} answered")


def store_reply(asks: list[BankAsk], blocks: list[Block], extraction: Extraction) -> LCLine:
    """Purpose:  Keep the reply of a bank with the requests it answers.
    Inputs:   asks - one for each line; blocks - rates of the reply; extraction.
    Output:   the first line it answers.
    Errors:   none.
    Security: a reply about one line never changes another one.
    Scope:    decisions D34, D35, D43
    """
    # A line that is not named keeps what it has.
    answered = [ask for ask in asks if not names_others(ask.line, blocks)] or asks[:1]
    # One by one.
    for ask in answered:
        # Its rates.
        note_reply(ask, block_for(ask.line, blocks), extraction)
    # For the mailbox.
    return answered[0].line


def forget_reply(extraction: Extraction) -> None:
    """Purpose:  Take a reply off its requests.
    Inputs:   extraction.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # As if it never came.
    BankAsk.objects.filter(reply_extraction=extraction).update(
        reply={}, reply_valid_until=None, reply_email=None, reply_extraction=None, reply_at=None
    )


def has_rate(ask: BankAsk | None, key: str) -> bool:
    """Purpose:  Say whether a bank replied with a rate for a part.
    Inputs:   ask - or None; key - of the part.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # A filled rate.
    return ask is not None and bool(ask.reply.get(key))


def chosen_asks(line: LCLine, choices) -> dict[str, BankAsk]:
    """Purpose:  The replies finance chose, by part.
    Inputs:   line; choices - id of the request by part key.
    Output:   request by part key.
    Errors:   ValidationFailed when a chosen reply has no rate for its part.
    Security: none.
    Scope:    decision D35
    """
    # Open requests of the line.
    asks = {str(ask.pk): ask for ask in line.asks.filter(closed=False).select_related("bank")}
    # As sent.
    sent = as_dict(choices)
    # Known parts.
    chosen = {key: asks.get(str(sent[key])) for key in sorted(PARTS.keys() & sent.keys())}
    # Each with a rate.
    usable = [has_rate(ask, key) for key, ask in chosen.items()]
    # None, or one without a rate.
    if not min(usable, default=False):
        # Plain message.
        raise ValidationFailed(
            code="ASK_CHOICE", message="Choose a bank reply that has a rate for each part."
        )
    # By part.
    return chosen


def quote_from(line: LCLine, chosen: dict[str, BankAsk], user) -> FundingQuote:
    """Purpose:  The quote made of the chosen replies, not saved yet.
    Inputs:   line; chosen - request by part; user.
    Output:   the quote; it no longer belongs to an email that filled it before.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Last days of the replies.
    days = [ask.reply_valid_until for ask in chosen.values() if ask.reply_valid_until]
    # The quote of the line or a new one; its cost statement stays.
    quote = quote_of(line) or FundingQuote(line=line)
    # Chosen by a person, so it is checked.
    quote.parts = {key: new_part(str(ask.bank), ask.reply[key], checked=True) for key, ask in chosen.items()}
    # The first reply that ends.
    quote.valid_until, quote.valid_confidence = min(days, default=None), 100
    # Where it came from.
    quote.source, quote.received_at, quote.entered_by = FundingQuote.Source.BANKS, timezone.now(), user
    # Nothing of an earlier email is left.
    quote.extraction = quote.source_email = quote.newer_email = quote.final_by = None
    # No corrections, no doubts.
    quote.edits, quote.doubts = {}, []
    # Not saved.
    return quote


def choose_replies(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command chooseReplies: make the quote of a line from the chosen bank replies.
    Inputs:   trade; body - {line, choices}; user - of finance.
    Output:   sentence for the history.
    Errors:   InvalidTransition, ValidationFailed.
    Security: none.
    Scope:    decision D35; BRD S4-A04
    """
    # Allowed.
    must_be_on()
    # An open line.
    line = open_line(trade, body)
    # The quote.
    quote_from(line, chosen_asks(line, body["choices"]), user).save()
    # History.
    record_action(user, "QUOTE_CHOSEN", line, f"{line}: chose the funding quote from the bank replies")
    # Draft and steps.
    hooks.run_settled(line_named(line.pk, trade), user)
    # For the history.
    return f"Chose the funding quote of {line} from the bank replies"
