"""Module: trades / value parsing.
Pure functions that turn document text such as "5,000 MT (+/-2% Seller's option)" or
"01 Aug - 31 Aug 2025" into numbers and dates. No database access; easy to test and reuse.
Scope: SOW steps 1-2 (structured trade values), step 5 (LC amounts)
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# First number in a text, with thousands separators and decimals.
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Three-letter currency codes seen in trade documents.
CURRENCY = re.compile(r"\b(USD|EUR|INR|SGD|GBP|AED)\b", re.IGNORECASE)
# Day, month name, optional year, for example "01 Aug 2025" or "01.Aug".
DAY_MONTH = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s./-]*([A-Za-z]{3,9})[\s.,/-]*(\d{4})?")
# Date formats tried for a single date, in order.
DATE_FORMATS = ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y", "%d %b, %Y")
# Short month names.
MONTHS = {
    name: index
    for index, name in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1
    )
}


def first_number(text: str) -> Decimal | None:
    """Purpose:  Read the first number in a text.
    Inputs:   text - for example "USD 1,174.00 PMT".
    Output:   the number, or None when there is none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # First number-looking part.
    match = NUMBER.search(text or "")
    # None when no number.
    if not match:
        # Nothing to read.
        return None
    try:
        # Drop thousands separators.
        return Decimal(match.group(0).replace(",", ""))
    except InvalidOperation:  # failure path
        # Not a valid number after all.
        return None


def currency_of(text: str, default: str = "USD") -> str:
    """Purpose:  Read the currency code in a text.
    Inputs:   text - for example "USD 1,174.00 PMT"; default - code when none is written.
    Output:   upper-case currency code.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # First currency code.
    match = CURRENCY.search(text or "")
    # Default when none is written.
    return match.group(1).upper() if match else default


def month_number(name: str) -> int | None:
    """Purpose:  Turn a month name into its number.
    Inputs:   name - "Aug", "August" and so on.
    Output:   1 to 12, or None for an unknown name.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # First three letters decide.
    return MONTHS.get(name[:3].lower())


def day_month_dates(text: str) -> list[date]:
    """Purpose:  Read every "day month [year]" date in a text, using the last year seen for dates without one.
    Inputs:   text - for example "01 Aug - 31 Aug 2025".
    Output:   the real dates in order.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Every day-month-year part.
    parts = DAY_MONTH.findall(text or "")
    # Last year written; parts without a year use it.
    year = last_year(parts)
    # One candidate date per part.
    found = [part_date(part, year) for part in parts]
    # Real dates only.
    return [item for item in found if item]


def last_year(parts: list[tuple[str, str, str]]) -> int | None:
    """Purpose:  Find the last year written among day-month-year parts.
    Inputs:   parts - (day, month, year) text parts.
    Output:   the year, or None when no part has one.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Years that are written.
    years = [int(year) for _, _, year in parts if year]
    # Last one, or None.
    return years[-1] if years else None


def part_date(part: tuple[str, str, str], default_year: int | None) -> date | None:
    """Purpose:  Build a date from one day-month-year part.
    Inputs:   part - (day, month, year) text; default_year - year to use when the part has none.
    Output:   the date, or None when the month or year is unknown or the date is not real.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Unpack the text parts.
    day, month_name, year = part
    # Month number from its name.
    month = month_number(month_name)
    # Year written, or the default.
    year_number = int(year) if year else default_year
    # Both are needed.
    if not (month and year_number):
        # Not a date.
        return None
    # Real calendar date or None.
    return safe_date(year_number, month, int(day))


def safe_date(year: int, month: int, day: int) -> date | None:
    """Purpose:  Build a date, or None when the parts do not form a real date.
    Inputs:   year, month, day - date parts.
    Output:   the date or None.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    try:
        # Real calendar date.
        return date(year, month, day)
    except ValueError:  # failure path
        # For example 31 February.
        return None


def date_window(text: str) -> tuple[date | None, date | None]:
    """Purpose:  Read a shipment window as first and last day.
    Inputs:   text - for example "01 Aug - 31 Aug 2025 (both dates included)".
    Output:   (first day, last day); (None, None) when not readable.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Dates in the text, invalid ones dropped.
    dates = [item for item in day_month_dates(text) if item]
    # Need at least one date.
    if not dates:
        # Not readable.
        return None, None
    # First and last date written.
    return dates[0], dates[-1]


def known_format_date(text: str) -> date | None:
    """Purpose:  Read a date written in one of the known numeric or long formats.
    Inputs:   text - cleaned date text.
    Output:   the date, or None when no format fits.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Try each known format.
    for pattern in DATE_FORMATS:
        try:
            # First format that fits wins.
            return datetime.strptime(text, pattern).date()
        except ValueError:  # failure path
            # Try the next format.
            continue
    # No format fits.
    return None


def single_date(text: str) -> date | None:
    """Purpose:  Read one date in any common format.
    Inputs:   text - for example "14 August 2025" or "2025-08-14".
    Output:   the date, or None when not readable.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Clean ordinal suffixes such as "14th".
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", (text or "").strip())
    # Known formats first, then the day-month reader.
    return known_format_date(cleaned) or next(iter(day_month_dates(cleaned)), None)
