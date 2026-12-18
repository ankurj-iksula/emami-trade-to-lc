"""Module: financing / the go-ahead of finance for an LC line.
Finance gives it on the screen, or with its final quote email. It is tied to the terms of the line, and it
goes away when these change.
Scope: decisions D32, D34, D41; BRD S4-W06, S4-A06
"""

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.financing.models import FundingQuote
from apps.financing.parts import PARTS, to_check
from apps.financing.terms import differences, terms_of
from apps.mailbox.panel import thresholds
from apps.plan import hooks
from apps.plan.lines import is_cad, is_locked, line_named, lines_of, missing_of, must_be_unlocked
from apps.plan.models import LCLine
from apps.plan.totals import total_reason
from apps.trades import steps
from apps.trades.models import Trade

# Most lines one command can release.
LINES_MAX = 50
# What can wait for a check besides the parts, with its name in a sentence.
OTHERS = {"validUntil": "valid until", "match": "what does not fit the LC line"}
# The step of the go-ahead.
STEP = 4


def quote_of(line: LCLine) -> FundingQuote | None:
    """Purpose:  The funding quote of a line.
    Inputs:   line.
    Output:   the quote or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # One quote for each line.
    return getattr(line, "quote", None)


def waiting_checks(quote: FundingQuote, high: int) -> list[str]:
    """Purpose:  The values of a quote that a person must look at.
    Inputs:   quote; high - "high" confidence in percent.
    Output:   part keys, "validUntil" and "match".
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # The last day and what does not fit.
    others = {"validUntil": quote.valid_confidence < high, "match": bool(quote.doubts)}
    # Parts first.
    return to_check(quote.parts, high) + [key for key, waits in others.items() if waits]


def check_reasons(quote: FundingQuote) -> list[str]:
    """Purpose:  Say which values of a quote a person must look at first.
    Inputs:   quote.
    Output:   one sentence, or none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Names of the parts and the other values.
    names = {key: name.lower() for key, name in PARTS.items()} | OTHERS
    # What waits.
    waiting = ", ".join(names[key] for key in waiting_checks(quote, thresholds()["high"]))
    # Plain words.
    return [f"Check the values of: {waiting}."] if waiting else []


def date_reasons(line: LCLine, quote: FundingQuote) -> list[str]:
    """Purpose:  Say why the dates of a quote do not allow the LC.
    Inputs:   line; quote.
    Output:   one sentence, or none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43 (a quote without a last day has no end)
    """
    # The LC date is always needed.
    if line.lc_date is None:
        # Plain message.
        return ["Enter the LC date."]
    # No last day.
    if quote.valid_until is None:
        # Fine.
        return []
    # As a date.
    last = quote.valid_until.isoformat()
    # Ended.
    if quote.valid_until < timezone.localdate():
        # A new quote.
        return [f"The quote ended on {last}. Get a new quote first."]
    # Before the LC date.
    return [f"The quote ends on {last}, before the LC date."] if quote.valid_until < line.lc_date else []


def go_ahead_reasons(line: LCLine) -> list[str]:
    """Purpose:  Say why the go-ahead cannot be given for a line yet.
    Inputs:   line.
    Output:   sentences; none when it can.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Values of the line.
    missing, quote = missing_of(line), quote_of(line)
    # Not complete.
    if missing:
        # Their names.
        return [f"Missing: {', '.join(missing)}."]
    # No quote.
    if quote is None or not quote.parts:
        # Plain message.
        return ["There is no funding quote yet."]
    # Checks and dates.
    return check_reasons(quote) + date_reasons(line, quote)


def record_release(line: LCLine, user, by_email: bool) -> None:
    """Purpose:  Store the go-ahead for a line.
    Inputs:   line - with its quote; user - of finance; by_email - given by the final quote email.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who and how is in the history.
    Scope:    decisions D34, D41, D42
    """
    # The quote.
    quote = line.quote
    # Who and when.
    quote.go_ahead_by, quote.go_ahead_at = user, timezone.now()
    # How, and for which terms.
    quote.go_ahead_by_email, quote.go_ahead_terms = by_email, terms_of(line)
    # Nothing waits any more.
    quote.final_by = None
    # Stored.
    quote.save()
    # How it was given.
    how = " with its final quote email" if by_email else ""
    # History.
    record_action(user, "GO_AHEAD_GIVEN", line, f"{line}: finance gave the go-ahead{how}")


def give_one(line: LCLine, user) -> None:
    """Purpose:  Give the go-ahead for one line on the screen.
    Inputs:   line; user - of finance.
    Output:   none.
    Errors:   InvalidTransition when it is locked, CAD or not ready.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Not at the bank.
    must_be_unlocked(line)
    # CAD has no LC.
    if is_cad(line):
        # Plain message.
        refuse(f"{line} is CAD. It needs no funding quote.", code="GO_AHEAD_CAD")
    # What is open.
    reasons = go_ahead_reasons(line)
    # Not ready.
    if reasons:
        # All reasons.
        refuse(f"{line}: {' '.join(reasons)}", code="GO_AHEAD_NOT_READY")
    # Given.
    record_release(line, user, by_email=False)
    # LC draft and steps.
    hooks.run_settled(line, user)


def give_go_ahead(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command giveGoAhead: finance allows the LC of one or more lines.
    Inputs:   trade; body - {lines}; user - of finance.
    Output:   sentence for the history.
    Errors:   ValidationFailed for a wrong list; see give_one.
    Security: OWASP A01 - only finance, checked by the command engine.
    Scope:    decision D34; BRD S4-W06
    """
    # The list.
    chosen = body["lines"]
    # A short list.
    if not isinstance(chosen, list) or not 0 < len(chosen) <= LINES_MAX:
        # Plain message.
        raise ValidationFailed(code="LINES_INVALID", message="Choose the LC lines for the go-ahead.")
    # Lines of this trade.
    lines = [line_named(item, trade) for item in chosen]
    # Each one, or none at all.
    for line in lines:
        # Given.
        give_one(line, user)
    # For the history.
    return f"Finance gave the go-ahead for {', '.join(map(str, lines))}"


def withdraw(line: LCLine) -> bool:
    """Purpose:  Remove the go-ahead from a line's quote.
    Inputs:   line.
    Output:   True when there was one.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # The quote.
    quote = quote_of(line)
    # None given.
    if quote is None or quote.go_ahead_at is None:
        # Nothing to remove.
        return False
    # Nobody gave it; the email does not give it a second time.
    quote.go_ahead_by = quote.go_ahead_at = quote.final_by = None
    # No terms.
    quote.go_ahead_by_email, quote.go_ahead_terms = False, {}
    # Stored.
    quote.save()
    # Removed.
    return True


def take_back(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command takeBackGoAhead: finance takes its go-ahead back.
    Inputs:   trade; body - {line}; user - of finance.
    Output:   sentence for the history.
    Errors:   InvalidTransition when the line is locked or has none.
    Security: none.
    Scope:    decision D34; BRD S4-A07
    """
    # The line.
    line = line_named(body["line"], trade)
    # Not at the bank.
    must_be_unlocked(line)
    # None given.
    if not withdraw(line):
        # Plain message.
        refuse(f"{line} has no go-ahead.", code="GO_AHEAD_NONE")
    # History.
    record_action(user, "GO_AHEAD_TAKEN_BACK", line, f"{line}: finance took the go-ahead back")
    # LC draft and steps.
    hooks.run_settled(line, user)
    # For the history.
    return f"Finance took the go-ahead for {line} back"


def close_asks(line: LCLine, effects: set) -> None:
    """Purpose:  Close the requests to banks that a change made wrong.
    Inputs:   line; effects - of the change.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Other terms or another trade.
    if effects & {hooks.Effect.MOVED, hooks.Effect.TERMS}:
        # A late reply is not used.
        line.asks.filter(closed=False).update(closed=True)


def is_outdated(line: LCLine, quote: FundingQuote, effects: set) -> bool:
    """Purpose:  Say whether a change of the line makes the go-ahead wrong.
    Inputs:   line; quote; effects - of the change.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # A quote that ends before the new date.
    by_date = hooks.Effect.DATE in effects and bool(date_reasons(line, quote))
    # Or other terms.
    return by_date or hooks.Effect.TERMS in effects


def on_change(line: LCLine, effects: set, _user) -> list[str]:
    """Purpose:  Hook: remove what a change of the line made out of date in its financing.
    Inputs:   line; effects - of the change; _user - not used.
    Output:   sentences about what was removed.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D42 (the quote itself stays with the line)
    """
    # Requests to banks.
    close_asks(line, effects)
    # The quote.
    quote = quote_of(line)
    # Its go-ahead.
    removed = quote is not None and is_outdated(line, quote, effects) and withdraw(line)
    # What happened.
    return ["Finance must give the go-ahead again."] if removed else []


def release_by_email(line: LCLine, quote: FundingQuote) -> None:
    """Purpose:  Give the go-ahead of a final quote email as soon as nothing is open any more.
    Inputs:   line; quote - with final_by.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - only for the terms that were there when the email came; anything else needs a
              person.
    Scope:    decision D41
    """
    # The line changed since.
    if differences(line, quote.go_ahead_terms):
        # A person decides.
        quote.final_by = None
        # Stored.
        quote.save(update_fields=["final_by", "updated_at"])
    # Nothing open.
    elif not go_ahead_reasons(line):
        # Given.
        record_release(line, quote.final_by, by_email=True)


def drop_outdated(line: LCLine, quote: FundingQuote, user) -> None:
    """Purpose:  Remove a go-ahead that was given for other terms.
    Inputs:   line; quote - released; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D42
    """
    # What is different.
    if not differences(line, quote.go_ahead_terms):
        # Still right.
        return
    # Go-ahead, documents and typed values.
    for sentence in hooks.run_resets(line, {hooks.Effect.TERMS}, user):
        # History.
        record_action(user, "LINE_RESET", line, f"{line}: {sentence}")


def on_settled(line: LCLine, user) -> None:
    """Purpose:  Hook: keep the go-ahead in step with the saved line.
    Inputs:   line; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D41, D42
    """
    # The quote; the bank's copy never changes.
    quote = None if is_locked(line) else quote_of(line)
    # Released for other terms.
    if getattr(quote, "go_ahead_at", None):
        # Removed.
        drop_outdated(line, quote, user)
    # Waiting for the line or for a check.
    elif getattr(quote, "final_by_id", None):
        # Given when nothing is open.
        release_by_email(line, quote)


def lines_waiting(lines: list[LCLine]) -> list[LCLine]:
    """Purpose:  The lines that need a go-ahead.
    Inputs:   lines.
    Output:   lines without one; CAD lines and lines at the bank need none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Each line.
    return [
        line
        for line in lines
        if not is_cad(line) and not is_locked(line) and not getattr(quote_of(line), "go_ahead_at", None)
    ]


def ready(trade: Trade) -> list[str]:
    """Purpose:  Reasons Step 4 cannot be completed yet.
    Inputs:   trade.
    Output:   sentences; none when it can.
    Errors:   none.
    Security: none.
    Scope:    decision D34; BRD S4-W06
    """
    # Its lines.
    lines = lines_of(trade)
    # None.
    if not lines:
        # Plain message.
        return ["No LC line is linked to this trade yet."]
    # Total quantity.
    total = total_reason(trade, lines)
    # Lines without the go-ahead.
    waiting = ", ".join(map(str, lines_waiting(lines)))
    # Both reasons.
    return ([total] if total else []) + (
        [f"The finance go-ahead is missing for {waiting}."] if waiting else []
    )


def on_trade(trade: Trade, user) -> None:
    """Purpose:  Hook: open Step 4 again when a change broke it after it was completed.
    Inputs:   trade; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D42
    """
    # Not completed, or still complete.
    if steps.current_step(trade) <= STEP or not (reasons := ready(trade)):
        # Nothing to do.
        return
    # Back to Step 4.
    steps.undo_from(trade, STEP, user)
    # History.
    record_action(user, "STEP_REOPENED", trade, f"Financing is open again. {' '.join(reasons)}")
