"""Module: vessels / checklist of a nomination.
Gathers the facts the compliance rules need (the checked vessel values, the contract quantity, the
ETA and Emami's approved class list), runs the rules and says what still blocks approval: a vessel
field nobody checked, or a flagged or check-by-hand line nobody accepted with a reason.
Scope: SOW step 3; BRD S3-A02, S3-A04, S3-A05; defaults Q7, Q8, Q-S3-A02-1, Q-S3-A05-1
"""

import math
import re
from datetime import date

from apps.extraction import review
from apps.masters.models import setting
from apps.trades.models import Trade
from apps.trades.values import first_number, single_date
from apps.vessels.compliance import PASS, Check, Facts, run_checks
from apps.vessels.models import VesselNomination
from apps.vessels.records import day_of

# Admin setting holding the approved class societies; it starts empty (Q8).
CLASS_KEY = "approved_class_societies"
# Separators between society names in the setting.
LIST_SPLIT = re.compile(r"[,;\n]")


def need_of(trade: Trade | None) -> int | None:
    """Purpose:  The contract quantity plus its tolerance, in whole MT rounded up.
    Inputs:   trade - the trade, or None for an unlinked nomination.
    Output:   the quantity, or None when the trade or its quantity is not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F04; default Q-S3-F04-1
    """
    # No trade or no quantity yet.
    if trade is None or trade.quantity_mt is None:
        # Not known.
        return None
    # Tolerance percent, 0 when not written.
    tolerance = first_number(trade.tolerance) or 0
    # Rounded up, so the vessel must carry the whole upper limit.
    return math.ceil(trade.quantity_mt * (1 + tolerance / 100))


def approved_societies() -> tuple[str, ...]:
    """Purpose:  Emami's approved class societies from the admin setting.
    Inputs:   none.
    Output:   the names; empty while the admin has not filled the list.
    Errors:   none.
    Security: none.
    Scope:    default Q8
    """
    # Names separated by commas, semicolons or lines.
    return tuple(name.strip() for name in LIST_SPLIT.split(setting(CLASS_KEY)) if name.strip())


def values_of(nomination: VesselNomination) -> dict[str, str]:
    """Purpose:  The nomination's vessel values, the user's edits winning over the reading.
    Inputs:   nomination - the nomination.
    Output:   key to value; empty when the nomination has no reading.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-1
    """
    # Values through the review engine.
    return review.values_of(nomination.extraction) if nomination.extraction else {}


def facts_of(nomination: VesselNomination) -> Facts:
    """Purpose:  Gather what the compliance rules look at for one nomination.
    Inputs:   nomination - the nomination.
    Output:   the facts.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04; default Q8 (insurance judged on the ETA, else today)
    """
    # ETA day, if known.
    eta = day_of(nomination.eta)
    # Facts for the rules.
    return Facts(
        values=values_of(nomination),
        need_mt=need_of(nomination.trade),
        on_date=eta or date.today(),
        on_label=f"the ETA ({eta.isoformat()})" if eta else "today",
        societies=approved_societies(),
    )


def checks_of(nomination: VesselNomination | None) -> list[Check]:
    """Purpose:  The checklist of a nomination.
    Inputs:   nomination - the nomination, or None.
    Output:   one line per rule; empty without a nomination.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04
    """
    # Nothing nominated, nothing to check.
    return run_checks(facts_of(nomination)) if nomination else []


def check_view(check: Check) -> dict:
    """Purpose:  One checklist line in the CheckResult shape.
    Inputs:   check - the line.
    Output:   the CheckResult dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W04, S3-A03
    """
    # Screen shape, field by field.
    return {
        "id": check.id,
        "name": check.name,
        "crit": check.crit,
        "actual": check.actual,
        "result": check.result,
        "note": check.note,
    }


def open_lines(nomination: VesselNomination) -> list[Check]:
    """Purpose:  The flagged or check-by-hand lines nobody accepted with a reason yet.
    Inputs:   nomination - the nomination.
    Output:   the open lines.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A05-1
    """
    # Every line that is not a pass and has no reason.
    return [
        line for line in checks_of(nomination) if line.result != PASS and not nomination.acks.get(line.id)
    ]


def line_to_accept(nomination: VesselNomination, rule: str) -> Check | None:
    """Purpose:  The flagged or check-by-hand line a user wants to accept.
    Inputs:   nomination - the nomination; rule - the rule id.
    Output:   the line, or None when the rule is unknown or passes.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A05-1
    """
    # Same rule, not a pass.
    return next((line for line in checks_of(nomination) if line.id == rule and line.result != PASS), None)


def unchecked_fields(nomination: VesselNomination) -> bool:
    """Purpose:  Say whether a vessel field still needs the user's check.
    Inputs:   nomination - the nomination.
    Output:   True when a field is neither checked by a person nor read with high confidence.
    Errors:   none.
    Security: OWASP A04 - no approval on values nobody looked at.
    Scope:    default Q-S3-A02-1 (the user confirms or edits every field)
    """
    # A nomination with no reading has nothing read to check.
    if nomination.extraction is None:
        # Nothing to check.
        return False
    # Threshold once.
    high = review.high_threshold()
    # Any field not checked.
    return any(not review.is_checked(field, high) for field in nomination.extraction.fields.all())


def insurance_view(values: dict[str, str]) -> list[dict]:
    """Purpose:  The insurance lines of a nomination in the screen shape.
    Inputs:   values - the vessel values.
    Output:   the P and I line and the hull and machinery line, each as read.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F03; default Q-S3-F03-1
    """
    # Both covers as read.
    pi, hm = values.get("insurance_status", ""), values.get("hm_insurance", "")
    # One line each, with the expiry date written in it.
    return [
        {"kind": "P and I", "insurer": pi or None, "expiry": review_date(pi)},
        {"kind": "Hull and machinery", "insurer": hm or None, "expiry": review_date(hm)},
    ]


def review_date(text: str) -> str | None:
    """Purpose:  The expiry date written in an insurance text, as ISO text.
    Inputs:   text - the insurance text.
    Output:   the date, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F03
    """
    # Date, if any.
    found = single_date(text)
    # ISO text or None.
    return found.isoformat() if found else None
