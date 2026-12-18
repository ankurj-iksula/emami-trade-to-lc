"""Module: trades / the commodity a trade is matched to in the Commodity Master.
The commodity name stays on the trade as the document writes it. In Step 1 the user also chooses the
matching record of the Commodity Master; the system may suggest one but never chooses it. MIS finds
trades by this choice.
Scope: BRD S1-F02, S6-F04, S6-A01; defaults Q-S1-F02-1, Q-S6-F04-1
"""

from apps.core.audit import Change
from apps.core.errors import ValidationFailed
from apps.masters.models import Commodity
from apps.trades.models import Trade

# Field key the Step 1 screen uses.
KEY = "commodityMaster"
# Field name in the audit log.
LABEL = "Commodity in the master"


def is_near(written: str, name: str) -> bool:
    """Purpose:  Say whether one commodity name is written inside the other, whatever the case.
    Inputs:   written - the name in the document; name - the name in the master.
    Output:   True when one holds the other; an empty name fits nothing.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F02-1
    """
    # Without spaces around and without case.
    short, long = sorted((written.strip().lower(), name.strip().lower()), key=len)
    # One inside the other.
    return bool(short) and short in long


def suggested(written: str) -> str:
    """Purpose:  The id of the one master record whose name fits the commodity as written.
    Inputs:   written - the commodity name in the document.
    Output:   the id as text; "" when no record or more than one fits.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F02-1 (the system may suggest one but does not choose it)
    """
    # The same name wins over a similar one.
    same = list(Commodity.objects.filter(description__iexact=written.strip()))
    # Else every similar name.
    fits = same or [row for row in Commodity.objects.all() if is_near(written, row.description)]
    # Only a single fit is worth suggesting.
    return str(fits[0].pk) if len(fits) == 1 else ""


def field_view(trade: Trade, written: str) -> dict:
    """Purpose:  The choice as one row of the Step 1 field list.
    Inputs:   trade - the trade; written - the commodity as the document writes it.
    Output:   a TcField dict; value is the chosen record's id, raw is the suggested one.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F02-1
    """
    # Chosen record, "" when none.
    chosen = str(trade.commodity_master_id or "")
    # Screen shape; never counted as read from the document.
    return {
        "group": "Commercial",
        "key": KEY,
        "value": chosen,
        "original": "",
        "confidence": 0,
        "raw": "" if chosen else suggested(written),
        "edited": False,
        "checked": bool(chosen),
        "found": False,
        "bodyValue": None,
    }


def record_of(value) -> Commodity | None:
    """Purpose:  The Commodity Master record a choice names.
    Inputs:   value - the id as text, or "" for no choice.
    Output:   the record, or None for no choice.
    Errors:   ValidationFailed when the id is not in the master.
    Security: OWASP A03 - only an id that is in the master.
    Scope:    default Q-S1-F02-1
    """
    # No choice.
    if value == "":
        # Cleared.
        return None
    # The record with exactly this id; the master is a short list.
    record = next((row for row in Commodity.objects.all() if str(row.pk) == value), None)
    # Unknown.
    if record is None:
        # Plain message.
        raise ValidationFailed(
            code="COMMODITY_UNKNOWN", message="Choose a commodity from the commodity master."
        )
    # Found.
    return record


def choose(trade: Trade, value) -> Change:
    """Purpose:  Store the user's choice on the trade.
    Inputs:   trade; value - the record's id as text, or "" to clear the choice.
    Output:   the Change for the audit trail.
    Errors:   ValidationFailed from record_of.
    Security: OWASP A09 - the old and the new record are audited.
    Scope:    default Q-S1-F02-1
    """
    # Record before and after.
    old, new = trade.commodity_master, record_of(value)
    # Stored.
    trade.commodity_master = new
    # Save one column.
    trade.save(update_fields=["commodity_master", "updated_at"])
    # Plain sentence.
    note = "Chose the commodity from the master" if new else "Cleared the commodity choice"
    # Names, not ids.
    return Change(note, LABEL, str(old or ""), str(new or ""))


def clear(trade: Trade) -> None:
    """Purpose:  Hook: a revised TC was accepted, so the user chooses again. The caller saves the trade.
    Inputs:   trade.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q-S1-F02-1
    """
    # No choice until the user makes one for the revised TC.
    trade.commodity_master = None


def master_ids() -> dict[str, int]:
    """Purpose:  Master ids by commodity name, for trades with no choice, such as contract-only trades.
    Inputs:   none.
    Output:   {name without case: id}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01
    """
    # One query.
    return {name.lower(): pk for pk, name in Commodity.objects.values_list("pk", "description")}
