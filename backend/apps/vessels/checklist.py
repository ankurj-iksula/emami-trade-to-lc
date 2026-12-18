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
from apps.trades.values import first_number
from apps.vessels.compliance import PASS, Check, Facts, run_checks
from apps.vessels.figures import last_date
from apps.vessels.limits import run_limits
from apps.vessels.models import VesselNomination
from apps.vessels.records import day_of

# Admin setting holding the approved class societies; it starts empty (Q8).
CLASS_KEY = "approved_class_societies"
# Admin settings holding the two limits; they start empty (Q7).
AGE_KEY, DEMURRAGE_KEY = "vessel_max_age_years", "vessel_max_demurrage_usd"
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


def limit_of(key: str) -> int | None:
    """Purpose:  One vessel limit an administrator set.
    Inputs:   key - the setting key.
    Output:   the limit, or None while the setting is empty.
    Errors:   none.
    Security: none.
    Scope:    default Q7 (an empty setting means "check by hand")
    """
    # Stored as text.
    text = setting(key)
    # Whole number or not set.
    return int(text) if text.isdigit() else None


def email_imo(nomination: VesselNomination) -> str | None:
    """Purpose:  The IMO number the nomination email gives when it differs from the Q88.
    Inputs:   nomination - the nomination.
    Output:   the email's IMO number, or None when they agree or only one gives it.
    Errors:   none.
    Security: none.
    Scope:    Q-S3-A04-1; default Q2 (the file value is used, the email value is shown)
    """
    # Nothing read.
    if nomination.extraction is None:
        # No value.
        return None
    # The IMO field, if read.
    field = nomination.extraction.fields.filter(key="imo_number").first()
    # Its body value, when it differs from the file.
    return (field.body_value or None) if field else None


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
        email_imo=email_imo(nomination) or "",
        port=nomination.discharge_port,
        contract_port=getattr(nomination.trade, "discharge_port", ""),
        max_age=limit_of(AGE_KEY),
        max_demurrage=limit_of(DEMURRAGE_KEY),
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
    if nomination is None:
        # No lines.
        return []
    # Gathered once.
    facts = facts_of(nomination)
    # The four checks, then the port and the two limits.
    return run_checks(facts) + run_limits(facts)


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


def field_reasons(nomination: VesselNomination) -> list[str]:
    """Purpose:  What the user still has to do with the vessel fields before approval.
    Inputs:   nomination - the nomination.
    Output:   plain sentences; empty when every field has a value a person checked.
    Errors:   none.
    Security: OWASP A04 - no approval on values nobody looked at, however confident the reading was.
    Scope:    defaults Q-S3-A02-1 (the user confirms or edits every field), Q-S3-M01-1 (fills the missing)
    """
    # A nomination with no reading has no fields.
    if nomination.extraction is None:
        # Nothing to check.
        return []
    # Fields nobody checked; an empty field is never checked.
    waiting = [row for row in nomination.extraction.fields.all() if not review.checked_by_person(row)]
    # Every one is checked.
    if not waiting:
        # Nothing to do.
        return []
    # Fill the empty ones, then check the rest.
    return [*empty_reason(waiting), "Check every vessel field first."]


def empty_reason(rows: list) -> list[str]:
    """Purpose:  Ask the user to fill the vessel fields that have no value.
    Inputs:   rows - the fields nobody checked.
    Output:   one sentence, or an empty list.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M01-1
    """
    # Named, so the user knows where to look.
    names = ", ".join(row.label for row in rows if not row.final_value)
    # One sentence for all of them.
    return [f'Fill in: {names}. Write "Not given" when the document does not say.'] if names else []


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
    # Last date written, if any.
    found = last_date(text)
    # ISO text or None.
    return found.isoformat() if found else None
