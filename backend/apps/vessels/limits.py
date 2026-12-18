"""Module: vessels / port and limit lines of the checklist.
Three lines next to the four compliance checks: the discharge port against the contract, and the
vessel age and the demurrage rate against the limits an administrator sets. Both limits start empty,
and while a limit is empty its line asks for a check by hand. Pure functions, like compliance.py.
Scope: SOW step 3; BRD S3-A04, S3-F06; defaults Q7, Q-S3-A04-1
"""

from decimal import Decimal

from apps.trades.values import first_number
from apps.vessels.compliance import FLAG, HAND, NOT_FOUND, PASS, Check, Facts
from apps.vessels.figures import same_place, year_in

# Note of a line whose limit is not set.
NO_LIMIT = "The administrator has not set a limit. Check this by hand."


def check_port(facts: Facts) -> Check:
    """Purpose:  Rule: the discharge port of the nomination is the one in the contract.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; hand when one of the two is not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04; default Q-S3-A04-1
    """
    # What the contract asks for.
    crit = f"The contract's discharge port ({facts.contract_port or 'not known yet'})"
    # Line without a result yet.
    line = ("port", "Discharge port", crit, facts.port or NOT_FOUND)
    # One side missing.
    if not (facts.port and facts.contract_port):
        # A person compares.
        return Check(*line, HAND, "One of the two ports is not known. Compare them by hand.")
    # Same port, or a difference.
    if same_place(facts.port, facts.contract_port):
        # Rule met.
        return Check(*line, PASS, "")
    # Flagged, never corrected.
    return Check(*line, FLAG, "The nomination and the contract name different discharge ports.")


def check_age(facts: Facts) -> Check:
    """Purpose:  Line: the vessel age against the administrator's limit.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; hand while the limit is empty or the year built is not read.
    Errors:   none.
    Security: none.
    Scope:    default Q7
    """
    # Year built, if read.
    built = year_in(facts.values.get("built_year", ""))
    # Age in the year of the ETA (or today).
    age = None if built is None else facts.on_date.year - built
    # What the vessel has.
    actual = NOT_FOUND if age is None else f"{age} years (built {built})"
    # Compared with the limit.
    return limit_line(("age", "Vessel age", "years old", actual), age, facts.max_age)


def check_demurrage(facts: Facts) -> Check:
    """Purpose:  Line: the demurrage rate against the administrator's limit.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; hand while the limit is empty or the rate is not read.
    Errors:   none.
    Security: none.
    Scope:    default Q7
    """
    # Rate as read.
    text = facts.values.get("demurrage", "")
    # Compared with the limit.
    return limit_line(
        ("demurrage", "Demurrage", "USD per day", text or NOT_FOUND), first_number(text), facts.max_demurrage
    )


def limit_line(parts: tuple[str, str, str, str], value: int | Decimal | None, limit: int | None) -> Check:
    """Purpose:  One line that compares a value with a limit the administrator may leave empty.
    Inputs:   parts - (rule id, name, unit, what the vessel has); value - the figure, or None;
              limit - the limit, or None.
    Output:   the checklist line.
    Errors:   none.
    Security: none.
    Scope:    default Q7 (an empty setting means "check by hand")
    """
    # Parts of the line.
    rule, name, unit, actual = parts
    # The administrator has not set it.
    if not limit:
        # A person checks.
        return Check(rule, name, "No limit set", actual, HAND, NO_LIMIT)
    # What is asked for.
    crit = f"At most {limit:,} {unit}"
    # Nothing to compare.
    if value is None:
        # A person checks.
        return Check(rule, name, crit, actual, HAND, "This was not found. Check it in the Q88.")
    # Within the limit, or above it.
    result = (PASS, "") if value <= limit else (FLAG, f"This is above the limit of {limit:,} {unit}.")
    # Result line.
    return Check(rule, name, crit, actual, *result)


# The three lines, in checklist order.
RULES = (check_port, check_age, check_demurrage)


def run_limits(facts: Facts) -> list[Check]:
    """Purpose:  Run the port, age and demurrage lines.
    Inputs:   facts - the gathered facts.
    Output:   one line per rule.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04; default Q7
    """
    # Each rule once.
    return [rule(facts) for rule in RULES]
