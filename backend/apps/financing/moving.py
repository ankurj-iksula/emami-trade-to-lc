"""Module: financing / an approved quote on another trade.
A quote can go to another LC line until the application is given to the bank. The user sees what is different
there and confirms it. When finance confirms, the quote stays approved.
Scope: decision D42
"""

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.roles import Area, can_change
from apps.financing.goahead import date_reasons, quote_of
from apps.financing.models import FundingQuote
from apps.financing.terms import differences, terms_of
from apps.plan import hooks
from apps.plan.lines import is_cad, line_named, missing_of, must_be_unlocked
from apps.plan.models import LCLine


def question_of(line: LCLine, gaps: list[str]) -> str:
    """Purpose:  The question before an approved quote is used for other terms.
    Inputs:   line - that gets the quote; gaps - what is different.
    Output:   one sentence.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # All differences together.
    return f"The quote was approved for other values than {line} has. {'; '.join(gaps)}."


def accept(line: LCLine, quote: FundingQuote, user) -> None:
    """Purpose:  Keep a go-ahead for other terms when finance confirmed them.
    Inputs:   line; quote - released; user.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - a user without the go-ahead right does not keep it; on_settled then removes it.
    Scope:    decision D42
    """
    # Not finance.
    if not can_change(user, Area.GO_AHEAD):
        # A new go-ahead is needed.
        return
    # For the new terms.
    quote.go_ahead_terms = terms_of(line)
    # Stored.
    quote.save(update_fields=["go_ahead_terms", "updated_at"])
    # History.
    record_action(user, "GO_AHEAD_KEPT", line, f"{line}: finance confirmed the approved quote for its values")


def gaps_in(line: LCLine, quote: FundingQuote | None) -> list[str]:
    """Purpose:  What is different from the terms a quote was approved for.
    Inputs:   line; quote - or None.
    Output:   sentences; none without an approved quote.
    Errors:   none.
    Security: none.
    Scope:    decision D42
    """
    # Approved only.
    return differences(line, quote.go_ahead_terms) if getattr(quote, "go_ahead_at", None) else []


def on_confirm(line: LCLine, effects: set, confirmed: bool, user) -> None:
    """Purpose:  Hook: ask before a line takes its approved quote to another trade or supplier.
    Inputs:   line - with its new values, not saved yet; effects - of the change; confirmed; user.
    Output:   none.
    Errors:   InvalidTransition QUOTE_DIFFERS until the user confirms.
    Security: none.
    Scope:    decision D42
    """
    # Only such a move; other terms remove the go-ahead anyway.
    is_move = effects & {hooks.Effect.MOVED, hooks.Effect.TERMS} == {hooks.Effect.MOVED}
    # What is different there.
    gaps = gaps_in(line, quote_of(line)) if is_move else []
    # Not confirmed yet.
    if gaps and not confirmed:
        # The question.
        refuse(question_of(line, gaps), code=hooks.DIFFERS)
    # Confirmed.
    if gaps:
        # By finance, else the go-ahead goes.
        accept(line, quote_of(line), user)


def check_target(target: LCLine, quote: FundingQuote) -> None:
    """Purpose:  Check whether a line can take a quote.
    Inputs:   target; quote.
    Output:   none.
    Errors:   InvalidTransition QUOTE_MOVE with a plain reason.
    Security: none.
    Scope:    decision D42
    """
    # What the target still needs.
    missing = ", ".join(missing_of(target))
    # An approved quote that ended, or ends too early.
    dates = " ".join(date_reasons(target, quote)) if quote.go_ahead_at else ""
    # Rules in order.
    rules = (
        (quote.line_id == target.pk, "Choose another LC line."),
        (is_cad(target), f"{target} is CAD. It needs no funding quote."),
        (missing, f"{target} is not complete. Missing: {missing}."),
        (dates, f"{target}: {dates}"),
    )
    # First one that applies.
    broken = next((message for applies, message in rules if applies), None)
    # Not possible.
    if broken:
        # Its reason.
        refuse(broken, code="QUOTE_MOVE")


def check_move(line: LCLine, target: LCLine) -> FundingQuote:
    """Purpose:  Check whether a quote can move.
    Inputs:   line - that has it; target - that gets it.
    Output:   the quote.
    Errors:   InvalidTransition with a plain reason.
    Security: none.
    Scope:    decision D42
    """
    # Neither is at the bank.
    must_be_unlocked(line)
    # Nor the other.
    must_be_unlocked(target)
    # The quote.
    quote = quote_of(line)
    # None.
    if quote is None:
        # Plain message.
        refuse(f"{line} has no funding quote.", code="QUOTE_MOVE")
    # The other line.
    check_target(target, quote)
    # Possible.
    return quote


def questions_of(quote: FundingQuote, target: LCLine) -> list[str]:
    """Purpose:  What a user must confirm before a quote moves.
    Inputs:   quote; target - that gets it.
    Output:   sentences; none when nothing is different.
    Errors:   none.
    Security: none.
    Scope:    decision D42
    """
    # Other terms than those it was approved for.
    gaps = gaps_in(target, quote)
    # A quote that would be lost.
    own = [f"{target} has its own funding quote. It will be replaced."] if quote_of(target) else []
    # Both.
    return ([question_of(target, gaps)] if gaps else []) + own


def put_on(quote: FundingQuote, line: LCLine, target: LCLine) -> None:
    """Purpose:  Move a quote to its new line.
    Inputs:   quote; line - that had it; target - that gets it.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # The one that was there.
    FundingQuote.objects.filter(line=target).delete()
    # Its new line.
    quote.line = target
    # Stored.
    quote.save(update_fields=["line", "updated_at"])
    # Finance is asked again for the line that lost it.
    line.quote_asked_at = None
    # Stored.
    line.save(update_fields=["quote_asked_at", "updated_at"])


def settle_both(line: LCLine, target: LCLine, user) -> None:
    """Purpose:  Bring both lines up to date after a move.
    Inputs:   line; target; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Read again, the one that got the quote first.
    for item in (line_named(target.pk), line_named(line.pk)):
        # Documents made with another quote, or without one.
        for sentence in hooks.run_resets(item, {hooks.Effect.QUOTE}, user):
            # History.
            record_action(user, "LINE_RESET", item, f"{item}: {sentence}")
        # Go-ahead, draft and steps.
        hooks.run_settled(item, user)


def record_move(line: LCLine, target: LCLine, user) -> None:
    """Purpose:  Write the move of a quote into the history of both lines.
    Inputs:   line - that had it; target - that got it; user.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who moved an approved quote stays visible.
    Scope:    decision D42
    """
    # The line that lost it.
    record_action(user, "QUOTE_MOVED", line, f"{line}: its funding quote went to {target}")
    # The line that got it.
    record_action(user, "QUOTE_MOVED", target, f"{target}: got the quote of {line}")


def confirm_move(body: dict, quote: FundingQuote, target: LCLine, user) -> None:
    """Purpose:  Ask for the confirmation a move needs, and keep the approval when finance gave it.
    Inputs:   body - with confirm; quote; target; user.
    Output:   none.
    Errors:   InvalidTransition QUOTE_DIFFERS until the user confirms.
    Security: none.
    Scope:    decision D42
    """
    # What to confirm.
    questions = questions_of(quote, target)
    # Not confirmed yet.
    if questions and body.get("confirm") is not True:
        # All of them.
        refuse(" ".join(questions), code=hooks.DIFFERS)
    # Other terms.
    if gaps_in(target, quote):
        # By finance, else the go-ahead goes.
        accept(target, quote, user)


def move_quote(body: dict, user) -> str:
    """Purpose:  Action moveQuote: give the quote of one line to another, also of another trade.
    Inputs:   body - {line, to, confirm?}; user.
    Output:   sentence for the user.
    Errors:   NotFound; InvalidTransition with a reason, or QUOTE_DIFFERS until the user confirms.
    Security: OWASP A01 - a user without the go-ahead right moves the quote but not the approval for other
              terms.
    Scope:    decision D42
    """
    # Both lines.
    line, target = line_named(body["line"]), line_named(body["to"])
    # Possible.
    quote = check_move(line, target)
    # Confirmed.
    confirm_move(body, quote, target, user)
    # Moved.
    put_on(quote, line, target)
    # History of both.
    record_move(line, target, user)
    # Go-ahead, drafts and steps.
    settle_both(line, target, user)
    # For the user.
    return f"The funding quote of {line} is now on {target}."
