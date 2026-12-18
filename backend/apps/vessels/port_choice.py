"""Module: vessels / the port a discharge port is matched to in the port master.
The discharge port stays on the nomination as the document writes it. The user also chooses the
matching record of the port master, which holds the port code; the system may suggest one but never
chooses it. No outside port code list is loaded.
Scope: BRD S3-F06; default Q-S3-F06-1
"""

from apps.core.audit import Change
from apps.core.errors import ValidationFailed
from apps.masters.models import Port
from apps.trades.models import Trade
from apps.vessels.commands import not_done, vessel_of
from apps.vessels.figures import same_place
from apps.vessels.models import VesselNomination

# Field key the Step 3 screen uses.
KEY = "portMaster"
# Field name in the audit log.
LABEL = "Discharge port in the master"


def discharge_ports() -> list[Port]:
    """Purpose:  The ports of the master a cargo can be discharged at.
    Inputs:   none.
    Output:   the ports; load-only ports are left out.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F06-1
    """
    # A short list.
    return list(Port.objects.exclude(kind=Port.Kind.LOAD))


def suggested(written: str) -> str:
    """Purpose:  The id of the one port whose name fits the port as written.
    Inputs:   written - the discharge port in the document.
    Output:   the id as text; "" when no port or more than one fits.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F06-1 (the user selects the port)
    """
    # Ports whose name is in the text, or the other way round.
    fits = [port for port in discharge_ports() if same_place(port.name, written)]
    # Only a single fit is worth suggesting.
    return str(fits[0].pk) if len(fits) == 1 else ""


def with_choice(nomination: VesselNomination, rows: list[dict]) -> list[dict]:
    """Purpose:  Put the choice from the port master right after the discharge port as written.
    Inputs:   nomination - the nomination; rows - its fields in screen order.
    Output:   the rows with the choice.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F06-1
    """
    # Keys in screen order.
    keys = [row["key"] for row in rows]
    # Place after the discharge port, else the end.
    at = keys.index("discharge_port") + 1 if "discharge_port" in keys else len(rows)
    # Choice in its place.
    return [*rows[:at], field_view(nomination), *rows[at:]]


def field_view(nomination: VesselNomination) -> dict:
    """Purpose:  The choice as one row of the Step 3 field list.
    Inputs:   nomination - the nomination.
    Output:   a TcField dict; value is the chosen port's id, raw is the suggested one.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F06-1
    """
    # Chosen port, "" when none.
    chosen = str(nomination.port_id or "")
    # Screen shape; never counted as read from the document.
    return {
        "group": "Voyage",
        "key": KEY,
        "value": chosen,
        "original": "",
        "confidence": 0,
        "raw": "" if chosen else suggested(nomination.discharge_port),
        "edited": False,
        "checked": bool(chosen),
        "found": False,
        "manual": False,
        "worked": False,
        "bodyValue": None,
    }


def record_of(value) -> Port | None:
    """Purpose:  The port a choice names.
    Inputs:   value - the id as text, or "" for no choice.
    Output:   the port, or None for no choice.
    Errors:   ValidationFailed when the id is not a discharge port of the master.
    Security: OWASP A03 - only an id that is in the master.
    Scope:    default Q-S3-F06-1
    """
    # No choice.
    if value == "":
        # Cleared.
        return None
    # The port with exactly this id.
    port = next((item for item in discharge_ports() if str(item.pk) == value), None)
    # Unknown.
    if port is None:
        # Plain message.
        raise ValidationFailed(code="PORT_UNKNOWN", message="Choose a discharge port from the port master.")
    # Found.
    return port


def choose(trade: Trade, value, body: dict) -> Change:
    """Purpose:  Store the user's choice on the nomination in play.
    Inputs:   trade; value - the port's id as text, or "" to clear the choice; body - the
              command, with "nomination" when the trade has several vessels.
    Output:   the Change for the audit trail.
    Errors:   NotFound without a nomination; InvalidTransition once the vessel is approved, unless an
              accepted port change left the choice empty; ValidationFailed for an unknown port.
    Security: OWASP A04 - no change behind an approval; A09 - the old and the new port are audited.
    Scope:    defaults Q-S3-F06-1, Q-S3-A06-2
    """
    # Nomination in play.
    nomination = vessel_of(trade, body)
    # Port before and after.
    old, new = nomination.port, record_of(value)
    # A port that is already chosen does not change after approval.
    if old is not None:
        # Before approval only.
        not_done(trade)
    # Stored.
    nomination.port = new
    # Save one column.
    nomination.save(update_fields=["port", "updated_at"])
    # Plain sentence.
    note = "Chose the discharge port from the master" if new else "Cleared the discharge port choice"
    # Names, not ids.
    return Change(note, LABEL, str(old or ""), str(new or ""))


def reasons(nomination: VesselNomination) -> list[str]:
    """Purpose:  Say whether the port still has to be chosen before approval.
    Inputs:   nomination - the nomination.
    Output:   one sentence, or an empty list when chosen or when the master has no discharge port yet.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F06-1
    """
    # Chosen already, or nothing to choose from.
    if nomination.port_id or not discharge_ports():
        # Nothing to say.
        return []
    # What to do.
    return ["Choose the discharge port from the port master."]
