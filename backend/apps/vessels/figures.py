"""Module: vessels / figures written in Q88 text.
Reads the capacity in metric tonnes, the capacity in cubic metres, the last expiry date, the year
built and the port words out of text as the Q88 writes it. Pure functions; nothing is converted or guessed.
Scope: SOW step 3; BRD S3-F03, S3-F04; defaults Q7, Q8, Q-S3-F03-1, Q-S3-F04-1, Q-S3-A04-1
"""

import re
from datetime import date
from decimal import Decimal

from apps.trades.values import day_month_dates, first_number, known_format_date, numeric_dates

# A number with thousands separators.
FIGURE = r"(\d[\d,]*(?:\.\d+)?)"
# Units of each kind as documents write them.
UNITS = {
    "m3": r"(?:m3|m\^3|m\u00b3|cbm|cu\.?\s?m|cubic\s+met(?:re|er)s?)",
    "mt": r"(?:mt|m/t|metric\s+tons?|metric\s+tonnes?|tonnes?|tons?)",
}
# A figure followed by its unit, by unit name.
WITH_UNIT = {name: re.compile(rf"{FIGURE}\s*{unit}(?![a-z0-9])", re.I) for name, unit in UNITS.items()}
# A unit anywhere in the text, by unit name.
NAMED = {name: re.compile(rf"(?<![a-z]){unit}(?![a-z0-9])", re.I) for name, unit in UNITS.items()}
# A month-first date inside a longer text, for example "Feb 20, 2026".
MONTH_FIRST = re.compile(r"(?<![a-z])([a-z]{3,9}\s+\d{1,2},?\s+\d{4})(?!\d)", re.IGNORECASE)
# A year from 1950 to 2099.
YEAR = re.compile(r"(?<!\d)(?:19[5-9]\d|20\d{2})(?!\d)")
# Words of a place name.
PLACE_WORD = re.compile(r"[a-z0-9]+")
# Words around a port name that are not part of it.
PLACE_NOISE = {"port", "of", "any", "safe", "berth", "cif", "cfr", "fob", "india"}


def amount_in(text: str, unit: str) -> Decimal | None:
    """Purpose:  The figure a text gives in one unit.
    Inputs:   text - for example "7,100 m3 / 6,500 MT"; unit - "mt" or "m3".
    Output:   the figure in that unit; None when the text gives none in it.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F04-1 (only figures in the same unit are compared; nothing is converted)
    """
    # A figure written right before its unit.
    found = WITH_UNIT[unit].search(text or "")
    # That figure.
    if found:
        # Without thousands separators.
        return Decimal(found.group(1).replace(",", ""))
    # "MT: 6,500" counts only when it is the one unit in the text.
    return first_number(text) if units_in(text) == [unit] else None


def units_in(text: str) -> list[str]:
    """Purpose:  The units a capacity text names.
    Inputs:   text - the capacity as read.
    Output:   "m3" and "mt", each when named.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F04-1
    """
    # Each unit found as a word.
    return [name for name, pattern in NAMED.items() if pattern.search(text or "")]


def last_date(text: str) -> date | None:
    """Purpose:  The last date written in an insurance text.
    Inputs:   text - for example "Test Club, 20/02/2026" or "20 Feb 2025 to 20 Feb 2026".
    Output:   the latest date, which is the expiry of a period; None when no full date is written.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F03; defaults Q8, Q-S3-F03-1
    """
    # Month-first dates in their known format.
    month_first = [known_format_date(found) for found in MONTH_FIRST.findall(text or "")]
    # Every date, however it is written.
    dates = [*day_month_dates(text or ""), *numeric_dates(text or ""), *filter(None, month_first)]
    # Latest one, if any.
    return max(dates, default=None)


def year_in(text: str) -> int | None:
    """Purpose:  The year written in a text.
    Inputs:   text - for example "March 2015".
    Output:   the first year, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q7 (vessel age)
    """
    # First four-digit year.
    found = YEAR.search(text or "")
    # As a number.
    return int(found.group()) if found else None


def place_words(text: str) -> str:
    """Purpose:  A port as plain words, for comparing two ways of writing it.
    Inputs:   text - for example "CIF Kandla Port, India".
    Output:   the words that name it, with a space around each, for example " kandla ".
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1
    """
    # Words that carry the name.
    words = [word for word in PLACE_WORD.findall((text or "").lower()) if word not in PLACE_NOISE]
    # Spaces around them make a whole-word search simple.
    return f" {' '.join(words)} " if words else ""


def same_place(left: str, right: str) -> bool:
    """Purpose:  Say whether two texts name the same port.
    Inputs:   left, right - ports as written.
    Output:   True when the words of one are inside the other, as with "Kandla" and "Kandla or Haldia".
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1 (a difference is flagged, never corrected)
    """
    # Plain words of both.
    first, second = place_words(left), place_words(right)
    # Both must name something.
    return bool(first and second) and (first in second or second in first)
