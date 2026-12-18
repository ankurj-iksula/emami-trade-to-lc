"""Module: financing / quote term parsing.
Pure functions that turn a bank's quote text, as read from its reply or typed by Treasury, into the
stored quote values. A value that cannot be read stays empty; nothing is guessed (BRD S4-W04).
Scope: SOW step 4, BRD S4-D03..S4-D05, S4-F03..S4-F08; defaults Q-S4-F04-1, Q-S4-F07-1, Q17
"""

import re
from decimal import Decimal

from apps.core.errors import ValidationFailed
from apps.financing.charges import charge_terms, currency_code, usd_amount
from apps.trades.currency import currency_in
from apps.trades.values import first_number, single_date

# A figure written as a percent.
PERCENT_FIGURE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:%|per\s?cent\b|pct\b)", re.IGNORECASE)
# A figure written in basis points.
BPS_FIGURE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:bps?\b|basis\s+points?\b)", re.IGNORECASE)
# Smallest step kept for a percent value (the column has 4 decimals).
PCT_STEP = Decimal("0.0001")
# A percent at or above this is not a real quote term.
PCT_LIMIT = Decimal(1000)
# Longest tenor accepted, in days (ten years).
TENOR_LIMIT = 3650
# Longest text kept per text term.
TEXT_LIMITS = {"funding_code": 80, "reference_rate": 40, "remarks": 500, "currency": 20}


def percent(text: str) -> Decimal | None:
    """Purpose:  Read a percent value such as "0.45%" or "0.45 percent p.a.".
    Inputs:   text - the value as written.
    Output:   the percent with 4 decimals, or None when no sensible number is written.
    Errors:   none.
    Security: OWASP A03 - the value is range checked before it is stored.
    Scope:    BRD S4-F04, S4-F06; default Q-S4-F04-1 (percent per year, same scale as written)
    """
    # First number in the text.
    number = first_number(text)
    # Missing or out of range values stay empty.
    if number is None or number >= PCT_LIMIT:
        # Nothing guessed.
        return None
    # Column scale.
    return number.quantize(PCT_STEP)


def rate(text: str) -> Decimal | None:
    """Purpose:  Read a rate written as a percent or in basis points, as percent per year.
    Inputs:   text - for example "0.45%", "45 bps" or "0.45".
    Output:   the percent ("45 bps" gives 0.45), or None when no rate is written. An amount of money
              is not a rate.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F04; default Q-S4-F04-1
    """
    # The figure marked as a percent wins, also in "45 bps (0.45%)".
    marked = PERCENT_FIGURE.search(text)
    # Same scale.
    if marked:
        # As written.
        return percent(marked.group(1))
    # A figure marked as basis points.
    points = BPS_FIGURE.search(text)
    # One hundredth of a percent each.
    if points:
        # Converted.
        return from_points(points.group(1))
    # A plain number is a percent; money is not.
    return None if currency_in(text) else percent(text)


def from_points(text: str) -> Decimal | None:
    """Purpose:  Turn basis points into a percent.
    Inputs:   text - the number of basis points.
    Output:   the percent, or None when no number is written.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F04, S4-F06; default Q-S4-F04-1
    """
    # The points as a number.
    number = first_number(text)
    # One hundredth of a percent each, range checked as a percent.
    return percent(f"{number / 100:f}") if number is not None else None


def margin(text: str) -> Decimal | None:
    """Purpose:  Read a margin from a bank reply: percent when written with "%", else basis points.
    Inputs:   text - the value as read; the reader's field is labelled in basis points.
    Output:   the margin in percent, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F06 (margin stored in percent)
    """
    # Marked with its unit.
    if PERCENT_FIGURE.search(text) or BPS_FIGURE.search(text):
        # As marked.
        return rate(text)
    # No unit: basis points, as the field is labelled.
    return from_points(text)


def days(text: str) -> int | None:
    """Purpose:  Read a tenor in days such as "180 days".
    Inputs:   text - the value as written.
    Output:   the whole number of days, or None.
    Errors:   none.
    Security: OWASP A03 - range checked.
    Scope:    BRD S4-F05
    """
    # First number.
    number = first_number(text)
    # Whole days from 1 to ten years only.
    if number is None or number != number.to_integral_value() or not 0 < number <= TENOR_LIMIT:
        # Nothing guessed.
        return None
    # Days.
    return int(number)


def text_term(key: str):
    """Purpose:  Make a reader for a free-text term that keeps the text as written.
    Inputs:   key - model field name, which sets the length limit.
    Output:   function(text) -> trimmed text, cut to the column size.
    Errors:   none.
    Security: OWASP A03 - size limited.
    Scope:    BRD S4-F03 (funding code as the bank wrote it), S4-F07; Q17 remarks
    """
    # Column size.
    limit = TEXT_LIMITS[key]
    # Trimmed and cut.
    return lambda text: str(text or "").strip()[:limit]


# Reader field key to (model field, reader) for a bank reply.
FROM_READING = {
    "funding_code": ("funding_code", text_term("funding_code")),
    "confirmation_cost_pct": ("confirmation_cost_pct", rate),
    "tenor_days": ("tenor_days", days),
    "margin_bps": ("margin_pct", margin),
    "reference_rate": ("reference_rate", text_term("reference_rate")),
    "valid_until": ("valid_until", single_date),
}
# Screen key (QuoteKey in frontend/src/api/types.ts) to (model field, reader) for a value Treasury types.
FROM_SCREEN = {
    "fundingCode": ("funding_code", text_term("funding_code")),
    "confPct": ("confirmation_cost_pct", rate),
    "tenorDays": ("tenor_days", days),
    "marginPct": ("margin_pct", rate),
    "refRate": ("reference_rate", text_term("reference_rate")),
    "validUntil": ("valid_until", single_date),
    "remarks": ("remarks", text_term("remarks")),
    "currency": ("currency", currency_code),
    "chargeUsd": ("charge_usd", usd_amount),
}
# Text columns store "" for empty; the others store None.
TEXT_COLUMNS = frozenset(TEXT_LIMITS)


def from_reading(values: dict[str, str]) -> dict:
    """Purpose:  Turn a bank reply's read values into quote columns.
    Inputs:   values - reader key to value text (edited values win).
    Output:   model field to value; an unreadable value is empty, never guessed. An unreadable validity
              keeps its text on the reading, and quote_checks.validity_unread blocks submission until it
              is typed by hand.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W04, S4-A04; default Q-S4-A04-2 (reference rate and validity read when stated)
    """
    # One reader per term.
    terms = {column: read(values.get(key, "")) for key, (column, read) in FROM_READING.items()}
    # Currency and charge wording.
    return terms | charge_terms(values)


def unstated(values: dict[str, str]) -> set[str]:
    """Purpose:  The quote columns a bank reply says nothing about.
    Inputs:   values - reader key to value text.
    Output:   model field names; a value the bank wrote but that cannot be read is not among them.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A04-2 (a later reply that gives only a new validity keeps the other terms)
    """
    # Terms with no text in the reply.
    silent = {column for key, (column, _read) in FROM_READING.items() if not values.get(key, "").strip()}
    # Currency and charge go together.
    charge = charge_terms(values)
    # Added when the reply names neither.
    return silent if any(charge.values()) else silent | set(charge)


def screen_text(key: str, value) -> str:
    """Purpose:  Check a typed quote value's key and type, and give it as trimmed text.
    Inputs:   key - screen key such as "fundingCode"; value - the value sent, None to clear.
    Output:   the trimmed text, at most 500 characters ("" for None).
    Errors:   ValidationFailed for an unknown key or a value that is not text, a number or None.
    Security: OWASP A03 - known keys and simple types only.
    Scope:    BRD S4-A06
    """
    # Known keys; text, plain numbers or None only (a boolean is not a number here).
    if key not in FROM_SCREEN or not isinstance(value, str | int | float | None) or isinstance(value, bool):
        # Plain message.
        raise ValidationFailed(code="QUOTE_VALUE_INVALID", message="This quote value cannot be changed.")
    # Trimmed and size limited; None clears.
    return "" if value is None else str(value).strip()[:500]


def from_screen(key: str, value) -> tuple[str, object]:
    """Purpose:  Turn one value Treasury typed into its quote column and stored value.
    Inputs:   key - screen key such as "fundingCode"; value - the text typed ("" or None clears).
    Output:   (model field, value to store).
    Errors:   ValidationFailed for an unknown key or a value that cannot be read.
    Security: OWASP A03 - known keys only, typed and range checked.
    Scope:    BRD S4-A06 (Treasury edits); default Q-S4-A04-3 (quote typed by hand)
    """
    # Checked text.
    text = screen_text(key, value)
    # Column and reader.
    column, read = FROM_SCREEN[key]
    # Read it; empty clears the value.
    stored = read(text) if text else ("" if column in TEXT_COLUMNS else None)
    # A non-empty value that cannot be read is refused rather than stored wrong.
    if text and stored in (None, ""):
        # Plain message.
        raise ValidationFailed(code="QUOTE_VALUE_INVALID", message="This value could not be read. Check it.")
    # Column and value.
    return column, stored


def shown(value) -> str | None:
    """Purpose:  A stored quote value as text, for the edit history.
    Inputs:   value - a stored value (text, number, date or None).
    Output:   the text, or None for an empty value.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A06, S4-A08 (edits kept apart from the extraction)
    """
    # Empty values read as None.
    if value in (None, ""):
        # Nothing.
        return None
    # Dates as ISO text; decimals without trailing zeros.
    return value.isoformat() if hasattr(value, "isoformat") else plain(value)


def plain(value) -> str:
    """Purpose:  A number or text without trailing decimal zeros.
    Inputs:   value - a Decimal, number or text.
    Output:   the text, for example "0.45".
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # Decimals in fixed notation, normalised.
    return f"{value.normalize():f}" if isinstance(value, Decimal) else str(value)
