"""Module: lc / Step 5 wiring.
Tells the engines about Step 5: its commands (frontend contract.ts), its step rules, its screen
section and its file prefix. Holds no business rule.
Scope: ADR-001; SOW step 5
"""

from apps.core.engines.commands import Command, fixed_area, register
from apps.core.roles import Area
from apps.lc import cancel, drafts, files, generate, handlers, remake, sections, sending
from apps.mailbox import outbound
from apps.mailbox.files import register_file_kind
from apps.mailbox.models import OutboundEmail
from apps.trades import steps
from apps.trades.detail import register_section


def register_step() -> None:
    """Purpose:  Register Step 5 commands, rules, section and file kind.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: every command changes the LC area; the dispatcher checks the role.
    Scope:    ADR-001; BRD S5-A02..S5-A09, S5-X04
    """
    # Area of every Step 5 command.
    area = fixed_area(Area.LC)
    # Drafts.
    register(Command("createLc", area, drafts.create_lc, (), ("S5-A02", "S5-A03")))
    # Drafts made again after a hold.
    register(Command("remakeLc", area, remake.remake_lc, ("reason",), ("S5-A03", "S5-M06")))
    # One draft taken off the trade, kept for the record.
    register(Command("cancelDraft", area, cancel.cancel_draft, ("lc", "reason"), ("S5-A02",)))
    # Field edits.
    register(Command("editSwift", area, handlers.edit_swift, ("bank", "key", "value"), ("S5-A08", "S5-W05")))
    # Declarations.
    register(
        Command(
            "setDeclaration", area, handlers.set_declaration, ("bank", "key", "value"), ("S5-F17", "S5-F19")
        )
    )
    # Documents.
    register(Command("generatePack", area, generate.generate_pack, ("bank",), ("S5-A05", "S5-A06", "S5-W16")))
    # Approval workflow.
    register(Command("submitPack", area, handlers.submit_pack, ("bank",), ("S5-A09", "S5-W17")))
    # Approval by a second user.
    register(Command("approvePack", area, handlers.approve_pack, ("bank",), ("S5-A09",)))
    # Return for changes.
    register(Command("returnPack", area, handlers.return_pack, ("bank", "reason"), ("S5-W17", "S5-A09")))
    # Email to the bank.
    register(Command("emailPack", area, sending.email_pack, ("bank", "email"), ("S5-X04",)))
    # LC number.
    register(Command("recordLc", area, sending.record_lc, ("bank", "lcNo", "issuedOn"), ("S5-A09",)))
    # A failed send gives the pack back.
    outbound.on_outcome(OutboundEmail.Purpose.LC_PACK, sending.note_outcome)
    # Step rules: set attributes, never replace the rules object.
    steps.RULES[5].ready = drafts.ready
    # Holds on any reopen at or before Step 5.
    steps.RULES[5].on_reopened.append(drafts.reopened)
    # Screen section.
    register_section(sections.packs_section)
    # Generated files under /api/files/lcd-<pk>.
    register_file_kind("lcd", files.lcd_resolver)
