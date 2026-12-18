"""Module: plan / reading one cell of the plan.
Turns a cell into a value, a text to compare with, and a confidence. A name that is not exactly a master
record, or a number or date that is not clear, gets a low confidence and is shown to a person.
Scope: decisions D31, D43; BRD S4-A02
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from apps.masters.models import Commodity
from apps.masters.workbook import plain
from apps.plan.models import LCLine
from apps.plan.names import bank_named, supplier_named
from apps.trades.values import first_number, single_date

# Confidence of a clear value, of a likely one, and of none.
SURE, LIKELY, NONE = 100, 60, 0
# A number with nothing but its unit or currency around it.
ONLY_NUMBER = re.compile(
    r"(?:usd|us\$|\$)?\s*\d[\d,]*(?:\.\d+)?\s*(?:mts?|pmt|usd|tons?|tonnes)?", re.IGNORECASE
)
# A text that is one full date and nothing else.
ONLY_DATE = re.compile(
    r"\d{1,4}(?:st|nd|rd|th)?[\s./-]+(?:\d{1,2}|[a-z]{3,9})[\s.,/-]+\d{2,4}"
    r"|[a-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}",
    re.IGNORECASE,
)
# A date whose day and month can be swapped.
EITHER_WAY = re.compile(r"(0?[1-9]|1[0-2])[/.-](0?[1-9]|1[0-2])[/.-]\d{2,4}")
# Usance days such as "180 days from BL", and the most days that make sense.
DAYS, DAYS_MAX = re.compile(r"\b(\d{1,4})\s*-?\s*days?\b", re.IGNORECASE), 3650
# Words that make a number larger.
SCALES = (
    (re.compile(r"\b(?:crores?|cr)\b", re.IGNORECASE), Decimal(10_000_000)),
    (re.compile(r"(?:\b|(?<=\d))(?:millions?|mn|mio|mln)\b", re.IGNORECASE), Decimal(1_000_000)),
    (re.compile(r"\b(?:lakhs?|lacs?)\b", re.IGNORECASE), Decimal(100_000)),
    (re.compile(r"'000|\bthousands?\b", re.IGNORECASE), Decimal(1000)),
)
# Steps and limits of the stored numbers.
RATE_STEP, QTY_STEP, NUMBER_MAX = Decimal("0.0001"), Decimal("0.001"), Decimal("1e9")
# A cent.
CENT_STEP = Decimal("0.01")


@dataclass(frozen=True)
class Cell:
    """One value of a plan row."""

    # The value as changeLine takes it, or None when it could not be read.
    value: object
    # The text as written, to compare versions with.
    text: str
    # 0 to 100.
    confidence: int = SURE


# A cell with nothing in it.
EMPTY = Cell(None, "", NONE)


def date_text(text: str) -> Cell:
    """Purpose:  Read a date written as text.
    Inputs:   text.
    Output:   the ISO day; only likely when its day and month can be swapped, or when the text holds more
              than one full date.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # As one date.
    found = single_date(text)
    # Not a date.
    if found is None:
        # A person reads it.
        return Cell(None, text, NONE)
    # One full date that cannot be read in two ways.
    is_clear = ONLY_DATE.fullmatch(text) and not EITHER_WAY.fullmatch(text)
    # Unclear ones are asked.
    return Cell(found.isoformat(), text, SURE if is_clear else LIKELY)


def day_cell(raw) -> Cell:
    """Purpose:  Read a date.
    Inputs:   raw - the cell.
    Output:   the ISO day.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # A real date cell without its time, or a text.
    return (
        Cell(raw.isoformat()[:10], raw.isoformat()[:10]) if isinstance(raw, date) else date_text(plain(raw))
    )


def scale_in(text: str) -> Decimal:
    """Purpose:  The factor a text names, for example 1,000,000 for "million".
    Inputs:   text.
    Output:   the factor, 1 when none is named.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # First word found.
    return next((factor for pattern, factor in SCALES if pattern.search(text)), Decimal(1))


def decimal_in(text: str, step: Decimal, scale: Decimal = Decimal(1)) -> Decimal | None:
    """Purpose:  The number in a text, rounded for storage.
    Inputs:   text; step - smallest stored part; scale - factor.
    Output:   the number above zero, or None.
    Errors:   none.
    Security: OWASP A03 - a very large number is refused.
    Scope:    decisions D31, D43
    """
    # First number with its factor.
    number = (first_number(text) or Decimal(0)) * scale
    # Outside of the limits.
    try:
        # Rounded.
        return number.quantize(step) if 0 < number < NUMBER_MAX else None
    except InvalidOperation:  # failure path
        # Not a number.
        return None


def short(number: Decimal) -> str:
    """Purpose:  Write a number without trailing zeros.
    Inputs:   number.
    Output:   for example "1174.5".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Never with an exponent.
    return f"{number.normalize():f}"


def number_cell(raw, step: Decimal, title: str = "") -> Cell:
    """Purpose:  Read a quantity, rate or value.
    Inputs:   raw - the cell; step - smallest stored part; title - of its column.
    Output:   the number as text; only likely when other words or a factor such as "million" stand with it.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # As text.
    text = plain(raw)
    # Factor in the cell or the title.
    scale = scale_in(f"{title} {text}")
    # As number.
    number = decimal_in(text, step, scale)
    # No number.
    if number is None:
        # A person reads it.
        return Cell(None, text, NONE)
    # Clear only as a plain number.
    is_clear = scale == 1 and ONLY_NUMBER.fullmatch(text)
    # Number as text, as the screen sends it.
    return Cell(short(number), text, SURE if is_clear else LIKELY)


def record_cell(text: str, found: tuple) -> Cell:
    """Purpose:  The cell of a master record.
    Inputs:   text - as written; found - (record or None, exact name).
    Output:   the record id.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Split.
    record, exact = found
    # Not in the master.
    if record is None:
        # A person chooses.
        return Cell(None, text, NONE)
    # Exact or near.
    return Cell(str(record.pk), text, SURE if exact else LIKELY)


def bank_cell(raw) -> Cell:
    """Purpose:  Read the LC bank.
    Inputs:   raw - the cell.
    Output:   the bank id of the Bank Master.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # By name.
    return record_cell(plain(raw), bank_named(plain(raw)))


def supplier_cell(raw) -> Cell:
    """Purpose:  Read the supplier.
    Inputs:   raw - the cell.
    Output:   the supplier id of the Supplier Master.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # By name.
    return record_cell(plain(raw), supplier_named(plain(raw)))


def commodity_cell(raw) -> Cell:
    """Purpose:  Find the commodity of a line in the Commodity Master.
    Inputs:   raw - the cell.
    Output:   the record id or None; a commodity is extra information, so it is never asked.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # As text.
    text = plain(raw)
    # Same name.
    found = Commodity.objects.filter(description__iexact=text).first() if text else None
    # With or without a record.
    return Cell(str(found.pk) if found else None, text)


def days_in(text: str) -> int | None:
    """Purpose:  The usance days a text names.
    Inputs:   text.
    Output:   days from 1 to 3650, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # With the word "days".
    found = DAYS.search(text)
    # As number.
    days = int(found.group(1)) if found else 0
    # Zero days is no usance.
    return days if 0 < days <= DAYS_MAX else None


def payment_of(text: str) -> dict | None:
    """Purpose:  The payment type named in a text.
    Inputs:   text - for example "180 days from BL", "LC at sight" or "CAD".
    Output:   {"kind", "days"}; None when none or several are named.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Days in the text.
    days = days_in(text)
    # What is named.
    found = {
        LCLine.Payment.CAD: re.search(r"\bcad\b|cash against", text, re.IGNORECASE),
        LCLine.Payment.SIGHT: re.search(r"\bsight\b", text, re.IGNORECASE),
        LCLine.Payment.USANCE: days,
    }
    # Their kinds.
    kinds = [kind.value for kind, match in found.items() if match]
    # None or several.
    if len(kinds) != 1:
        # A person reads it.
        return None
    # Kind and days.
    return {"kind": kinds[0], "days": days}


def payment_cell(kind_raw, tenor_raw=None) -> Cell:
    """Purpose:  Read the payment type from one or two columns.
    Inputs:   kind_raw - cell such as "LC at sight"; tenor_raw - cell with the days, a plain number or a
              text.
    Output:   the payment type.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Days as text.
    tenor = plain(tenor_raw)
    # A plain number means days.
    tenor = f"{tenor} days" if tenor.isdecimal() else tenor
    # Both together.
    text = " ".join(part for part in (plain(kind_raw), tenor) if part)
    # The type.
    found = payment_of(text)
    # Clear or not read.
    return Cell(found, text, SURE if found else NONE)


def text_cell(raw) -> Cell:
    """Purpose:  Read a plain text.
    Inputs:   raw - the cell.
    Output:   the text.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Shortened for storage.
    return Cell(plain(raw)[:120], plain(raw))
