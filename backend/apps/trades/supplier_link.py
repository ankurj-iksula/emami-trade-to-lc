"""Module: trades / the link from a trade's seller to the Supplier Master.
The seller's name stays on the trade as the document writes it. The system links it by itself only
when a master record has exactly the same name, whatever the case, spaces and punctuation. For any
other seller a user chooses the record with the command linkSupplier, at any step, also after the
steps are approved. MIS groups the trade with that record from then on.
Scope: BRD S6-F03, S6-M02; default Q-S6-M02-1
"""

from apps.core.audit import Change
from apps.core.engines.commands import Command, fixed_area, refuse, register
from apps.core.errors import ValidationFailed
from apps.core.roles import Area
from apps.masters.models import Supplier
from apps.trades.models import Trade

# Field name in the audit log.
LABEL = "Supplier in the master"


def plain(name: str) -> str:
    """Purpose:  A company name reduced to its letters and digits, without case.
    Inputs:   name - the name as written.
    Output:   for example "testsellersa" for "Test Seller, S.A."; "" for an empty name.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M02-1
    """
    # Letters and digits only.
    return "".join(char for char in name.casefold() if char.isalnum())


def same_name(name: str) -> Supplier | None:
    """Purpose:  Find the active supplier with exactly this name, ignoring case, spaces and punctuation.
    Inputs:   name - the seller's name as written.
    Output:   the supplier, or None when no record or more than one has the name.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M02-1
    """
    # Name to look for.
    wanted = plain(name)
    # The master is a short list.
    found = [row for row in Supplier.objects.filter(is_active=True) if wanted and plain(row.name) == wanted]
    # Only a single fit is certain.
    return found[0] if len(found) == 1 else None


def record_of(value) -> Supplier:
    """Purpose:  The active Supplier Master record a user chose.
    Inputs:   value - the record's id as text.
    Output:   the supplier.
    Errors:   ValidationFailed when the id is not an active supplier.
    Security: OWASP A03 - only an id that is in the master.
    Scope:    default Q-S6-M02-1
    """
    # The record with exactly this id; the master is a short list.
    record = next((row for row in Supplier.objects.filter(is_active=True) if str(row.pk) == value), None)
    # Unknown or switched off.
    if record is None:
        # Plain message.
        raise ValidationFailed(code="SUPPLIER_UNKNOWN", message="Choose a supplier from the supplier master.")
    # Found.
    return record


def link_supplier(trade: Trade, body: dict, _user) -> Change:
    """Purpose:  Command linkSupplier: link the trade's seller to a Supplier Master record.
    Inputs:   trade; body {"supplier": record id as text}; _user - unused (the engine audits who).
    Output:   the Change with the old and the new supplier.
    Errors:   ValidationFailed for an unknown record; InvalidTransition when it is linked already.
    Security: OWASP A09 - the old and the new record are audited; the name as written never changes.
    Scope:    BRD S6-M02; default Q-S6-M02-1
    """
    # Record before and after.
    old, new = trade.supplier, record_of(body["supplier"])
    # Nothing to do.
    if old == new:
        # Plain message.
        refuse(f"This trade is already linked to {new}.", code="SUPPLIER_LINKED")
    # Stored.
    trade.supplier = new
    # Save one column.
    trade.save(update_fields=["supplier", "updated_at"])
    # An LC draft takes its supplier clauses from the master, so its documents must be made again.
    trade.lc_applications.filter(status="draft").update(generated_at=None)
    # The seller as written, so the history says who was linked.
    note = f"Linked the seller {trade.seller_name} to the supplier master"
    # Names, not ids.
    return Change(note, LABEL, str(old or ""), str(new))


def register_supplier_link() -> None:
    """Purpose:  Add the linkSupplier command.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError when it is registered twice.
    Security: OWASP A01 - for whoever may change the trade confirmation; the sales contract area has
              the same roles (apps/core/roles.py), which a test checks.
    Scope:    default Q-S6-M02-1
    """
    # One command, open at every step.
    register(
        Command(
            "linkSupplier",
            fixed_area(Area.TRADE_CONFIRMATION),
            link_supplier,
            required=("supplier",),
            brd=("S6-F03", "S6-M02"),
        )
    )
