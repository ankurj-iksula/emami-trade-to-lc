"""Module: financing / Step 4 registration with the engines.
Registers the Step 4 commands, sets the Step 4 rules on the step engine (never replacing the rules
object), adds the Step 3 hook that creates the Financing Request, claims the bank quote document
kind and adds the screen section (ADR-001).
Scope: SOW step 4, BRD S4-A01..S4-A08
"""

from functools import partial

from apps.core.engines.commands import Command, fixed_area, register
from apps.core.roles import Area
from apps.extraction import routing
from apps.financing import (
    allocation,
    approval,
    closed,
    closed_view,
    cost_statement,
    quote_edit,
    quotes,
    records,
    rfq,
    split_checks,
)
from apps.financing.sections import financing_section
from apps.mailbox import outbound
from apps.mailbox.models import DocumentKind, OutboundEmail
from apps.trades import steps
from apps.trades.detail import register_section

# Command name, handler, required keys and BRD rows.
COMMANDS = (
    ("addAllocationBank", allocation.add_bank, ("bank",), ("S4-F01", "S4-A02")),
    ("removeAllocationBank", allocation.remove_bank, ("bank",), ("S4-A06",)),
    ("setAllocation", allocation.set_allocation, ("bank", "qty"), ("S4-A02", "S4-F02")),
    ("setVesselQuantity", split_checks.set_vessel_quantity, ("qty",), ("S4-A02", "S4-M04")),
    ("sendRfq", rfq.send_rfq, ("bank", "email"), ("S4-W03", "S4-A03")),
    ("editQuote", quote_edit.edit_quote, ("bank", "key", "value"), ("S4-A06", "S4-D03")),
    ("setCostStatement", cost_statement.set_cost_statement, ("bank", "fileId"), ("S4-D04",)),
    ("submitAllocation", approval.submit, (), ("S4-A06",)),
    ("approveAllocation", approval.approve, (), ("S4-W06", "S4-A06")),
    ("returnAllocation", approval.return_allocation, ("reason",), ("S4-A06",)),
    ("reopenAllocation", approval.reopen_allocation, ("reason",), ("S4-A07",)),
)


def register_step() -> None:
    """Purpose:  Tell the engines about Step 4.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration (a wiring mistake).
    Security: OWASP A01 - every command changes the financing area (Treasury and Finance).
    Scope:    ADR-001; SOW step 4
    """
    # Area of every Step 4 command.
    area = fixed_area(Area.FINANCING)
    # Commands.
    for name, handler, required, brd in COMMANDS:
        # One registration each; no command may change a closed request.
        register(Command(name, area, partial(closed.run_open, handler), required, brd))
    # Step rules: set attributes, never replace the object.
    rules = steps.RULES[4]
    # Readiness for approveAllocation and approveStep 4 alike.
    rules.ready = approval.ready
    # Second-user check and lock.
    rules.on_approved.append(approval.approved)
    # Reopen unlocks; Step 4 has no rejection in the BRD, so on_rejected stays None.
    rules.on_reopened.append(records.unlock_on_reopen)
    # The Financing Request starts when the vessel is approved.
    steps.RULES[3].on_approved.append(records.create_on_vessel_approval)
    # The thread of a sent RFQ, when the mail client gives it.
    outbound.on_outcome(OutboundEmail.Purpose.RFQ, rfq.note_conversation)
    # Bank replies.
    routing.register(DocumentKind.BANK_QUOTE, quotes.on_bank_quote)
    # A user corrects the link of a reply.
    routing.register_detacher(DocumentKind.BANK_QUOTE, quotes.detach)
    # Screen sections: the shown request, then the earlier closed ones.
    register_section(financing_section)
    # Closed requests of a replaced vessel.
    register_section(closed_view.closed_section)
