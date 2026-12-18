"""Module: plan / connecting the LC plan to the engines.
Scope: ADR-001; decisions D31, D33
"""

from apps.core.roles import Area, can_view
from apps.extraction import routing
from apps.mailbox.models import DocumentKind
from apps.plan import sources, versions
from apps.plan.hooks import run_finished, run_trades, settle
from apps.plan.lines import is_locked, lines_of
from apps.plan.shapes import Page, line_view
from apps.plan.totals import suggested, totals_view
from apps.trades.detail import register_section
from apps.trades.models import Trade


def plan_section(trade: Trade, user) -> dict:
    """Purpose:  Section of the trade screen: its LC lines.
    Inputs:   trade - the trade; user - who asks.
    Output:   lines, suggestedLines and lineTotals; empty without the view right.
    Errors:   none.
    Security: OWASP A01 - needs the plan view right.
    Scope:    decision D31
    """
    # No right, no data.
    if not can_view(user, Area.LC_PLAN):
        # Empty parts.
        return {"lines": [], "suggestedLines": [], "lineTotals": None}
    # Lines of the trade, and what all lines need.
    lines, page = lines_of(trade), Page(user)
    # Shape.
    return {
        "lines": [line_view(line, page) for line in lines],
        "suggestedLines": [line_view(line, page) for line in suggested(trade)],
        "lineTotals": totals_view(trade, lines),
    }


def trade_changed(trade: Trade, user) -> None:
    """Purpose:  Bring the open lines of a trade up to date after the trade changed.
    Inputs:   trade; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Lines that can still change.
    for line in (line for line in lines_of(trade) if not is_locked(line)):
        # Draft and quote.
        settle(line, user)
    # Its steps.
    run_trades(trade, user)
    # Requests for quotes.
    run_finished(user)


def register_plan() -> None:
    """Purpose:  Tell the engines about the LC plan.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError when registered twice.
    Security: none.
    Scope:    ADR-001
    """
    # The plan by email or upload.
    routing.register(DocumentKind.LC_PLAN, versions.on_lc_plan)
    # Taking a wrong one back.
    routing.register_detacher(DocumentKind.LC_PLAN, versions.detach)
    # Recognised by its file, without the AI.
    routing.RECOGNISERS.append(sources.recognise)
    # Every change of a trade.
    routing.TRADE_CHANGED.append(trade_changed)
    # Trade screen.
    register_section(plan_section)
