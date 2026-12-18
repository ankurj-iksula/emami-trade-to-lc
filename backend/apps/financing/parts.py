"""Module: financing / the three parts of a funding quote.
Scope: decision D34
"""

import re
from decimal import Decimal

from apps.core.errors import ValidationFailed
from apps.core.values import as_dict
from apps.trades.values import first_number

# Part key to its name, in screen order.
PARTS = {"conf": "Confirmation", "interim": "Interim funding", "ra": "RA funding"}
# Longest bank name and rate text.
TEXT_MAX = 120
# A figure marked as a percent.
PERCENT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:%|per\s?cent\b|pct\b)", re.IGNORECASE)
# The same in basis points.
POINTS = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:bps?\b|basis\s+points?\b)", re.IGNORECASE)
# Smallest stored part of a percent, and the first value that is no percent.
STEP, PERCENT_MAX = Decimal("0.0001"), Decimal(1000)


def figure_in(text: str) -> Decimal | None:
    """Purpose:  The first percent or basis point figure of a text.
    Inputs:   text - a rate as written.
    Output:   the figure in percent, or None.
    Errors:   none.
    Security: none.
    Scope:    decision D34; default Q-S4-F04-1
    """
    # A percent is taken before basis points.
    percent = PERCENT.search(text)
    # Either of them.
    found = percent or POINTS.search(text)
    # No such figure.
    if found is None:
        # Nothing read.
        return None
    # 100 basis points are one percent.
    return first_number(found.group(1)) / (1 if percent else 100)


def percent_of(rate: str) -> Decimal | None:
    """Purpose:  The percent per year in a rate text, for the MIS and the LC documents.
    Inputs:   rate - for example "0.85% p.a.", "85 bps" or "SOFR + 0.90%".
    Output:   the percent, or None when the text has no marked figure.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F04, S6-F09
    """
    # The figure in percent.
    value = figure_in(rate or "")
    # A larger number is no percent.
    return value.quantize(STEP) if value is not None and value < PERCENT_MAX else None


def new_part(bank: str, rate: str, confidence: int = 100, checked: bool = False) -> dict:
    """Purpose:  One part of a quote as it is stored.
    Inputs:   bank, rate - texts; confidence - 0 to 100; checked - a person looked at it.
    Output:   the part.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Four values.
    return {
        "bank": bank[:TEXT_MAX],
        "rate": rate[:TEXT_MAX],
        "confidence": confidence,
        "checked": checked,
    }


def to_check(parts: dict, high: int) -> list[str]:
    """Purpose:  The parts that were not read clearly and that nobody has checked.
    Inputs:   parts - the stored parts; high - "High" confidence of the settings, in percent.
    Output:   their keys.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Low and not checked.
    return [key for key, part in parts.items() if part["confidence"] < high and not part["checked"]]


def part_texts(sent) -> tuple[str, str]:
    """Purpose:  Bank and rate of a part as a user sent them.
    Inputs:   sent - the part from the screen.
    Output:   (bank, rate), trimmed; empty texts when missing.
    Errors:   none.
    Security: OWASP A03 - texts of a limited length.
    Scope:    decision D34
    """
    # What was sent.
    values = as_dict(sent)
    # Both texts.
    bank, rate = (str(values.get(name) or "").strip()[:TEXT_MAX] for name in ("bank", "rate"))
    # In this order.
    return bank, rate


def unchanged(old: dict | None, typed: dict, sent: dict) -> dict:
    """Purpose:  Keep the confidence of a part that a user sent back as it was.
    Inputs:   old - the stored part, or None; typed - the part as typed; sent - the part from the screen.
    Output:   the stored part, ticked when the user ticked it; or the typed part when a value differs.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Another bank or rate.
    if old is None or (old["bank"], old["rate"]) != (typed["bank"], typed["rate"]):
        # The typed values count.
        return typed
    # Ticked now or before.
    return old | {"checked": old["checked"] or sent.get("checked") is True}


def typed_part(key: str, sent, old: dict | None) -> dict | None:
    """Purpose:  Check one part that a user typed.
    Inputs:   key - the part; sent - {"bank", "rate", "checked"} or None; old - the stored part, if any.
    Output:   the part to store, or None when the user left it out.
    Errors:   ValidationFailed when only one of bank and rate is filled.
    Security: OWASP A03 - short plain texts.
    Scope:    decision D34
    """
    # Bank and rate.
    bank, rate = part_texts(sent)
    # An empty part is left out.
    if not bank and not rate:
        # No part.
        return None
    # They go together.
    if not bank or not rate:
        # Plain message.
        raise ValidationFailed(code="QUOTE_PART", message=f"{PARTS[key]}: enter both the bank and the rate.")
    # Typed by a person, so it is checked, unless it is what was there before.
    return unchanged(old, new_part(bank, rate, checked=True), as_dict(sent))


def typed_parts(sent, old: dict) -> dict:
    """Purpose:  Check all parts that a user typed.
    Inputs:   sent - part key to values; old - the stored parts.
    Output:   the parts to store.
    Errors:   ValidationFailed when no part is filled.
    Security: only known part keys are read.
    Scope:    decision D34
    """
    # What was sent.
    values = as_dict(sent)
    # Part by part.
    parts = {key: typed_part(key, values.get(key), old.get(key)) for key in PARTS}
    # Only filled ones.
    filled = {key: part for key, part in parts.items() if part}
    # Nothing typed.
    if not filled:
        # Plain message.
        raise ValidationFailed(code="QUOTE_EMPTY", message="Enter at least one part of the quote.")
    # Parts by key.
    return filled


def shown(part: dict | None) -> str:
    """Purpose:  A part as text for the history.
    Inputs:   part - the part, or None.
    Output:   "bank, rate" or an empty text.
    Errors:   none.
    Security: the audit log hides it from users without the financing right.
    Scope:    BRD S4-A06
    """
    # Both values.
    return f"{part['bank']}, {part['rate']}" if part else ""


# A floating rate with its period, for example "1M SOFR".
BASE = re.compile(
    r"(?:\b(?:\d{1,2}\s*M(?:onths?)?|overnight|term)\s+)?\b(?:SOFR|EURIBOR|SONIA|LIBOR)\b", re.IGNORECASE
)
# A minimum charge, for example "Min USD 350".
MINIMUM = re.compile(r"\bmin(?:imum)?\b\.?\s*(?:of\s+)?([A-Z]{3}\s*\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)
# Days the rate is for, for example "for 14 days".
FOR_DAYS = re.compile(r"\b(\d{1,4})\s*-?\s*days?\b", re.IGNORECASE)


def first_text(pattern: re.Pattern, text: str) -> str | None:
    """Purpose:  The first match of a pattern as neat text.
    Inputs:   pattern; text.
    Output:   its last group, else the whole match; None without a match.
    Errors:   none.
    Security: none.
    Scope:    decision D43
    """
    # Searched.
    found = pattern.search(text)
    # With single spaces.
    return " ".join(found.group(found.lastindex or 0).split()) if found else None


def terms_of(rate: str) -> dict | None:
    """Purpose:  Read the conditions inside a rate text.
    Inputs:   rate - for example "1M SOFR + 0.50% p.a. (for 14 days)".
    Output:   {"base", "margin", "minimum", "days"}, each None when not written; None when nothing is.
    Errors:   none.
    Security: none.
    Scope:    decision D43
    """
    # The figure in percent.
    margin, days = percent_of(rate), first_text(FOR_DAYS, rate)
    # Each condition.
    terms = {
        "base": first_text(BASE, rate),
        "margin": float(margin) if margin is not None else None,
        "minimum": first_text(MINIMUM, rate),
        "days": int(days) if days else None,
    }
    # Only when something is written.
    return terms if any(value is not None for value in terms.values()) else None
