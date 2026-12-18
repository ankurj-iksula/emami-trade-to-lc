"""Module: financing / connecting Step 4 to the engines.
Scope: ADR-001; decisions D33, D34, D35
"""

from apps.core.engines.commands import Command, fixed_area, register
from apps.core.roles import Area
from apps.extraction import routing
from apps.financing import asks, entry, goahead, incoming, moving, request, views
from apps.mailbox import outbound
from apps.mailbox.models import DocumentKind, OutboundEmail
from apps.plan import hooks
from apps.plan.views import ACTIONS
from apps.trades import steps
from apps.trades.detail import register_section

# Name, area, handler, required keys and BRD lines of each command.
COMMANDS = (
    ("saveQuote", Area.GO_AHEAD, entry.save_quote, ("line", "parts"), ("S4-A06", "S4-D03")),
    ("setCostStatement", Area.GO_AHEAD, entry.set_cost_statement, ("line", "fileId"), ("S4-D04",)),
    ("giveGoAhead", Area.GO_AHEAD, goahead.give_go_ahead, ("lines",), ("S4-W06", "S4-A06")),
    ("takeBackGoAhead", Area.GO_AHEAD, goahead.take_back, ("line",), ("S4-A07",)),
    ("sendQuoteRequest", Area.GO_AHEAD, request.send_request, (), ("S4-W03", "S4-A03")),
    ("askGoAhead", Area.LC, request.ask_go_ahead, (), ("S4-W06",)),
    ("askBank", Area.GO_AHEAD, asks.ask_bank, ("lines", "bank", "parts", "email"), ("S4-W03", "S4-A03")),
    ("chooseReplies", Area.GO_AHEAD, asks.choose_replies, ("line", "choices"), ("S4-A04",)),
)


def register_step() -> None:
    """Purpose:  Tell the engines about Step 4.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError when registered twice.
    Security: every command names the right it needs.
    Scope:    ADR-001
    """
    # Commands; most belong to Treasury and Finance.
    for name, area, handler, required, brd in COMMANDS:
        # One command.
        register(Command(name, fixed_area(area), handler, required, brd))
    # What completing Step 4 needs.
    steps.RULES[4].ready = goahead.ready
    # What a change of a line removes.
    hooks.RESETS.append(goahead.on_change)
    # The go-ahead belongs to one value.
    hooks.SETTLED.append(goahead.on_settled)
    # An approved quote on other terms needs a person.
    hooks.CONFIRMS.append(moving.on_confirm)
    # Step 4 opens again when a change broke it.
    hooks.TRADES.append(goahead.on_trade)
    # Requests to finance go out at the end of an action.
    hooks.FINISHED.append(request.ask_due)
    # The quote in the shape of a line.
    hooks.PARTS.append(views.quote_part)
    # Email threads of sent requests.
    # An action on the plan, because it can touch two trades.
    ACTIONS["moveQuote"] = (Area.LC_PLAN, ("line", "to"), moving.move_quote)
    # Threads of sent requests.
    outbound.on_outcome(OutboundEmail.Purpose.RFQ, asks.note_thread)
    # Of requests to finance.
    outbound.on_outcome(OutboundEmail.Purpose.QUOTE_ASK, request.note_thread)
    # Quotes that arrive.
    routing.register(DocumentKind.BANK_QUOTE, incoming.on_bank_quote)
    # Known without the AI.
    routing.RECOGNISERS.append(incoming.recognise)
    # And are taken off again.
    routing.register_detacher(DocumentKind.BANK_QUOTE, incoming.detach)
    # Trade screen.
    register_section(views.financing_section)
