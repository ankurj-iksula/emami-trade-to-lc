"""Module: lc / what keeps the final documents back.
An LC draft is open from the start. Its final documents are made only when the earlier facts are settled.
Scope: decisions D33, D34; BRD S5-A05
"""

from apps.core.engines.commands import refuse
from apps.lc.checks import contract_blocks, template_block
from apps.lc.models import LCApplication
from apps.plan.lines import lines_of, missing_of
from apps.plan.models import LCLine
from apps.plan.money import CENT
from apps.plan.totals import total_reason
from apps.trades import steps

# Steps that must be approved before the final documents.
NEEDED_STEPS = (2, 3)


def step_blocks(trade) -> list[str]:
    """Purpose:  Name the earlier steps that are still open.
    Inputs:   trade - the trade.
    Output:   sentences.
    Errors:   none.
    Security: none.
    Scope:    decision D33
    """
    # Step now.
    now = steps.current_step(trade)
    # The steps at or after it.
    return [
        f"Step {step}, {steps.STEP_NAMES[step].lower()}, is not approved."
        for step in NEEDED_STEPS
        if step >= now
    ]


def rate_block(line: LCLine) -> str:
    """Purpose:  Say whether the price of a line differs from the contract.
    Inputs:   line.
    Output:   one sentence, or "".
    Errors:   none.
    Security: OWASP A04 - an LC in another currency than the contract is never made.
    Scope:    decisions D32, D36
    """
    # The contract.
    trade = line.trade
    # Another currency.
    if line.currency != trade.currency:
        # Plain message.
        return f"The currency of {line} is {line.currency} and that of the contract is {trade.currency}."
    # No own rate, no price, or the same to the cent.
    if None in (line.rate, trade.price_per_mt) or abs(line.rate - trade.price_per_mt) <= CENT:
        # Fine.
        return ""
    # Both values.
    return (
        f"The rate of {line} is {line.rate:,.2f} and the contract price is {trade.price_per_mt:,.2f}. "
        "Correct one of them."
    )


def line_blocks(line: LCLine) -> list[str]:
    """Purpose:  Say what is missing on the line itself.
    Inputs:   line - the line.
    Output:   sentences.
    Errors:   none.
    Security: none.
    Scope:    decisions D32, D34
    """
    # Empty values.
    missing = ", ".join(missing_of(line))
    # The go-ahead of finance.
    released = getattr(getattr(line, "quote", None), "go_ahead_at", None)
    # In the order a user works.
    return (
        ([f"Missing on {line}: {missing}."] if missing else [])
        + [text for text in (rate_block(line),) if text]
        + ([] if released else ["Finance has not given the go-ahead yet."])
    )


def blocks_of(app: LCApplication) -> list[str]:
    """Purpose:  Every reason the final documents of a pack cannot be made yet.
    Inputs:   app - the pack.
    Output:   sentences; empty when they can.
    Errors:   none.
    Security: none.
    Scope:    decisions D33, D34; BRD S5-A05
    """
    # A cancelled draft has no line.
    if app.line is None:
        # Nothing to make.
        return ["This LC draft was cancelled."]
    # The trade and the total of its lines.
    trade, total = app.trade, total_reason(app.trade, lines_of(app.trade))
    # Earlier steps, total, line, contract and templates.
    return (
        step_blocks(trade)
        + ([total] if total else [])
        + line_blocks(app.line)
        + contract_blocks(trade)
        + [text for text in (template_block(app.bank),) if text]
    )


def must_be_free(app: LCApplication) -> None:
    """Purpose:  Stop a command while something keeps the final documents back.
    Inputs:   app - the pack.
    Output:   none.
    Errors:   InvalidTransition with the reasons.
    Security: checked on the server for every command that moves a pack on.
    Scope:    decisions D33, D34
    """
    # Every reason.
    reasons = blocks_of(app)
    # Something is open.
    if reasons:
        # All of them.
        refuse(" ".join(reasons), code="PACK_BLOCKED")
