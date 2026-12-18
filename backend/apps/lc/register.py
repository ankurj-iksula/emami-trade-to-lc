"""Module: lc / connecting Step 5 to the engines.
Scope: ADR-001; SOW step 5; decisions D33, D36
"""

from apps.core.engines.commands import Command, fixed_area, register
from apps.core.roles import Area
from apps.lc import drafts, files, generate, giving, handlers, sections, sending
from apps.mailbox import outbound
from apps.mailbox.files import register_file_kind
from apps.mailbox.models import OutboundEmail
from apps.plan import hooks
from apps.trades import steps
from apps.trades.detail import register_section

# Name, handler, required keys besides the line, and BRD lines of each command.
COMMANDS = (
    ("editSwift", handlers.edit_swift, ("key", "value"), ("S5-A08", "S5-W05")),
    ("setDeclaration", handlers.set_declaration, ("key", "value"), ("S5-F17", "S5-F19")),
    ("generatePack", generate.generate_pack, (), ("S5-A05", "S5-A06", "S5-W16")),
    ("submitPack", handlers.submit_pack, (), ("S5-A09", "S5-W17")),
    ("approvePack", handlers.approve_pack, (), ("S5-A09",)),
    ("returnPack", handlers.return_pack, ("reason",), ("S5-W17", "S5-A09")),
    ("giveToBank", giving.give_to_bank, ("date",), ("S5-X04", "S5-W17")),
    ("recordLc", sending.record_lc, ("lcNo", "issuedOn"), ("S5-A09",)),
)


def complete(trade, user) -> None:
    """Purpose:  Hook: complete Step 5 at once when every LC is already issued, or none is needed.
    Inputs:   trade - the trade whose Step 4 was approved; user - who.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D33
    """
    # Through the step engine.
    drafts.finish(trade, user)


def register_step() -> None:
    """Purpose:  Register Step 5 commands, rules, section and file kind.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError when something is registered twice.
    Security: every command names the right it needs.
    Scope:    ADR-001
    """
    # Commands of the LC team.
    for name, handler, required, brd in COMMANDS:
        # One command; each names its line.
        register(Command(name, fixed_area(Area.LC), handler, ("line", *required), brd))
    # An email to a bank needs the right of finance.
    register(
        Command("emailPack", fixed_area(Area.GO_AHEAD), sending.email_pack, ("line", "email"), ("S5-X04",))
    )
    # Outcome of that email.
    outbound.on_outcome(OutboundEmail.Purpose.LC_PACK, sending.note_outcome)
    # What completing Step 5 needs.
    steps.RULES[5].ready = drafts.ready
    # Completed by itself after Step 4.
    steps.RULES[4].on_approved.append(complete)
    # What a change of a line resets.
    hooks.RESETS.append(drafts.on_change)
    # Each saved line has its draft.
    hooks.SETTLED.append(drafts.refresh)
    # Trade screen.
    register_section(sections.packs_section)
    # Files of the packs.
    register_file_kind("lcd", files.lcd_resolver)
