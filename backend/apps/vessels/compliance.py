"""Module: vessels / compliance rules.
Pure checks of a nominated vessel: only the four checks the 9 June scope names (IMO number, capacity,
insurance, class; default Q7). Each rule gives one checklist line: pass, flag (a mismatch or an
expired item) or hand (the system cannot decide, a person checks). Nothing is guessed: a missing
value, a unit the system cannot compare or an empty admin list gives "hand".
Scope: SOW step 3; BRD S3-W05, S3-W06, S3-F02..S3-F05, S3-A04; defaults Q7, Q8, Q-S3-F03-1, Q-S3-F04-1
"""

import re
from dataclasses import dataclass
from datetime import date

from apps.vessels.figures import amount_in, last_date

# Line results, as the screen names them.
PASS, FLAG, HAND = "pass", "flag", "hand"
# Weights of the IMO check digit, from the first digit to the sixth.
IMO_WEIGHTS = (7, 6, 5, 4, 3, 2)
# Digits in an IMO number.
IMO_DIGITS = 7
# Shown when a value is not in the reading.
NOT_FOUND = "Not found"
# Insurance covers checked: (name, reading key).
COVERS = (("P and I", "insurance_status"), ("Hull and machinery", "hm_insurance"))


@dataclass(frozen=True)
class Facts:
    """Everything the rules look at, gathered once."""

    # Vessel values by field key, as checked by the user.
    values: dict[str, str]
    # Contract quantity plus tolerance in MT, rounded up; None when not known.
    need_mt: int | None
    # Day insurance must still be valid on: the ETA, else today (Q8).
    on_date: date
    # Words naming that day, for example "the ETA (2025-09-20)".
    on_label: str
    # Emami's approved class societies; empty means check by hand (Q8).
    societies: tuple[str, ...]
    # IMO number the nomination email gives when it differs from the Q88 (Q-S3-A04-1).
    email_imo: str = ""
    # Discharge port on the vessel record and in the contract.
    port: str = ""
    # The contract's discharge port; empty when not known.
    contract_port: str = ""
    # Administrator's limits; None while not set (Q7).
    max_age: int | None = None
    # Highest demurrage rate in USD per day.
    max_demurrage: int | None = None


@dataclass(frozen=True)
class Check:
    """One checklist line in the screen's terms (CheckResult)."""

    # Rule id.
    id: str
    # Rule name.
    name: str
    # What the rule asks for.
    crit: str
    # What this vessel has.
    actual: str
    # pass, flag or hand.
    result: str
    # Plain note for the user.
    note: str


def imo_is_valid(digits: str) -> bool:
    """Purpose:  Check an IMO number's check digit.
    Inputs:   digits - the digits of the number.
    Output:   True when there are 7 digits and the last one matches the weighted sum of the first six.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F02
    """
    # Seven digits are required.
    if len(digits) != IMO_DIGITS:
        # Not an IMO number.
        return False
    # Weighted sum of the first six digits; its last digit is the check digit.
    total = sum(int(digit) * weight for digit, weight in zip(digits[:6], IMO_WEIGHTS, strict=True))
    # Compare with the seventh digit.
    return total % 10 == int(digits[6])


def digits_of(text: str) -> str:
    """Purpose:  Keep only the digits of a text, for example of "IMO 9100009".
    Inputs:   text - the text.
    Output:   the digits, at most ten.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F02
    """
    # Digits only, column-sized.
    return "".join(filter(str.isdigit, text or ""))[:10]


def check_imo(facts: Facts) -> Check:
    """Purpose:  Rule: the IMO number has seven digits and a valid check digit.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; a different number in the nomination email is flagged.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F02, S3-A04; default Q-S3-A04-1
    """
    # Digits only.
    digits = digits_of(facts.values.get("imo_number", ""))
    # Line without a result yet.
    line = ("imo", "IMO number", "Seven digits with a valid check digit", digits or NOT_FOUND)
    # Nothing read: a person checks.
    if not digits:
        # Check by hand.
        return Check(*line, HAND, "The IMO number was not found. Check it in the Q88.")
    # The email names another number.
    if facts.email_imo:
        # Flagged until the user picks one.
        return Check(*line, FLAG, f"The nomination email gives {facts.email_imo}. Pick the right number.")
    # Valid or a mismatch.
    if imo_is_valid(digits):
        # Rule met.
        return Check(*line, PASS, "")
    # Flagged.
    return Check(*line, FLAG, "The check digit does not match. Ask the seller to confirm the IMO number.")


def check_capacity(facts: Facts) -> Check:
    """Purpose:  Rule: a capacity in MT covers the contract quantity plus tolerance.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; hand when the unit is not MT or a figure is missing.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W05, S3-F04; default Q-S3-F04-1 (no cubic metre to MT conversion)
    """
    # Capacity as read.
    text = facts.values.get("cargo_capacity_m3", "")
    # Line without a result yet.
    line = ("capacity", "Capacity", capacity_crit(facts.need_mt))
    # Why a person must compare, if so.
    hint = capacity_hint(text, facts.need_mt)
    # No figure, no MT unit, or no contract quantity.
    if hint:
        # Check by hand.
        return Check(*line, text or NOT_FOUND, HAND, hint)
    # Enough room, or a mismatch.
    result = (
        (PASS, "")
        if amount_in(text, "mt") >= facts.need_mt
        else (FLAG, "The capacity is below the quantity.")
    )
    # Result line.
    return Check(*line, text, *result)


def capacity_crit(need_mt: int | None) -> str:
    """Purpose:  What the capacity rule asks for, with the figure when known.
    Inputs:   need_mt - the contract quantity plus tolerance, or None.
    Output:   the requirement text.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F04
    """
    # Figure, when known.
    need = f" ({need_mt:,} MT)" if need_mt else ""
    # Requirement.
    return f"Capacity in MT covers the contract quantity plus tolerance{need}"


def capacity_hint(text: str, need_mt: int | None) -> str:
    """Purpose:  Explain why the capacity line needs a person.
    Inputs:   text - the capacity as read; need_mt - the contract quantity plus tolerance.
    Output:   the note; "" when the system can compare.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F04-1
    """
    # Nothing read.
    if not text:
        # Plain note.
        return "The capacity was not found. Check it in the Q88."
    # Unit the system does not compare.
    if amount_in(text, "mt") is None:
        # Plain note.
        return "The capacity is not given in MT. The system does not convert it, so compare it by hand."
    # Contract figure missing, or nothing to say.
    return "" if need_mt else "The contract quantity is not known yet. Compare the capacity by hand."


def check_insurance(facts: Facts) -> Check:
    """Purpose:  Rule: the P and I and the hull and machinery cover are valid on the ETA (or today).
    Inputs:   facts - the gathered facts.
    Output:   the checklist line: flag when a cover is missing or expired, hand when an expiry
              date is not read, pass when both covers are valid on the day.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W06, S3-F03; defaults Q8 and Q-S3-F03-1
    """
    # Both covers as read.
    covers = [(name, facts.values.get(key, "")) for name, key in COVERS]
    # Line without a result yet.
    line = ("insurance", "Insurance", f"P and I and hull cover valid on {facts.on_label}", cover_text(covers))
    # Result and note.
    return Check(*line, *cover_verdict(covers, facts))


def cover_verdict(covers: list[tuple[str, str]], facts: Facts) -> tuple[str, str]:
    """Purpose:  Judge the covers: flag, hand or pass, with the note.
    Inputs:   covers - (name, text) pairs; facts - for the day judged on.
    Output:   (result, note).
    Errors:   none.
    Security: none.
    Scope:    defaults Q8 and Q-S3-F03-1
    """
    # Covers missing or ending before the day.
    bad = covers_where(covers, lambda text: expired_or_missing(text, last_date(text), facts.on_date))
    # Covers with no expiry date read.
    undated = covers_where(covers, lambda text: last_date(text) is None)
    # Flag first.
    if bad:
        # Name the covers.
        return FLAG, f"{' and '.join(bad)} cover missing or ending before {facts.on_label}."
    # Hand when a date is not read, else pass.
    return (
        (HAND, f"Check the expiry of the {' and '.join(undated)} cover in the Q88.")
        if undated
        else (PASS, "")
    )


def covers_where(covers: list[tuple[str, str]], test) -> list[str]:
    """Purpose:  Names of the covers whose text passes a test.
    Inputs:   covers - (name, text) pairs; test - function of the text.
    Output:   the cover names.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F03-1
    """
    # Names in order.
    return [name for name, text in covers if test(text)]


def cover_text(covers: list[tuple[str, str]]) -> str:
    """Purpose:  The two covers as read, for the "actual" column.
    Inputs:   covers - (name, text) pairs.
    Output:   one line of text.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F03
    """
    # Each cover, or "not found".
    return "; ".join(f"{name}: {text or NOT_FOUND}" for name, text in covers)


def expired_or_missing(text: str, expiry: date | None, on_date: date) -> bool:
    """Purpose:  Say whether the insurance line is flagged: no cover read, or cover ending too early.
    Inputs:   text - the insurance text; expiry - its expiry date or None; on_date - the day judged on.
    Output:   True when flagged.
    Errors:   none.
    Security: none.
    Scope:    defaults Q8 and Q-S3-F03-1
    """
    # Missing, or expired before the day.
    return not text or (expiry is not None and expiry < on_date)


def check_class(facts: Facts) -> Check:
    """Purpose:  Rule: the class society is on Emami's approved list.
    Inputs:   facts - the gathered facts.
    Output:   the checklist line; hand when the society is missing or the list is empty.
    Errors:   none.
    Security: names are escaped before use in a pattern.
    Scope:    BRD S3-F05, S3-A04; default Q8
    """
    # Society as read.
    text = facts.values.get("classification_society", "")
    # Line without a result yet.
    line = ("class", "Class society", "Society on Emami's approved list", text or NOT_FOUND)
    # Nothing to compare.
    if not text or not facts.societies:
        # Check by hand.
        return Check(*line, HAND, class_hint(text))
    # Rule met, or flagged.
    result = (
        (PASS, "") if on_list(text, facts.societies) else (FLAG, "This society is not on the approved list.")
    )
    # Result line.
    return Check(*line, *result)


def on_list(text: str, societies: tuple[str, ...]) -> bool:
    """Purpose:  Say whether a society text names one of the approved societies, as whole words.
    Inputs:   text - the society as read; societies - the approved names.
    Output:   True when one is named.
    Errors:   none.
    Security: names are escaped before use in a pattern.
    Scope:    default Q8
    """
    # Whole-word match on any approved name.
    return any(re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE) for name in societies)


def class_hint(text: str) -> str:
    """Purpose:  Explain why the class line needs a person.
    Inputs:   text - the society as read.
    Output:   the note.
    Errors:   none.
    Security: none.
    Scope:    default Q8
    """
    # Nothing read, or no list yet.
    return (
        "Emami's list of approved class societies is empty. Check the society by hand."
        if text
        else "The class society was not found. Check it in the Q88."
    )


# The four checks, in checklist order (default Q7).
RULES = (check_imo, check_capacity, check_insurance, check_class)


def run_checks(facts: Facts) -> list[Check]:
    """Purpose:  Run every compliance rule.
    Inputs:   facts - the gathered facts.
    Output:   one line per rule.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04
    """
    # Each rule once.
    return [rule(facts) for rule in RULES]
