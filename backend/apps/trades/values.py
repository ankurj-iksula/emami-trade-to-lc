"""Module: trades / value parsing.
Pure functions that turn document text such as "5,000 MT (+/-2% Seller's option)" or
"01 Aug - 31 Aug 2025" into numbers and dates. No database access; easy to test and reuse.
Scope: SOW steps 1-2 (structured trade values), step 5 (LC amounts)
"""

import re
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# Digits of a year written short, and the century it stands for.
YEAR_SHORT, CENTURY = 2, 2000
# First number in a text, with thousands separators and decimals.
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Three-letter currency codes seen in trade documents.
CURRENCY = re.compile(r"\b(USD|EUR|INR|SGD|GBP|AED)\b", re.IGNORECASE)
# A month name or its short form as a whole word, so "Marine" is not read as March.
MONTH = (
    r"(?<![a-z])(january|february|march|april|may|june|july|august|september|sept|october|november|december"
    r"|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)(?![a-z])"
)
# Day, month name, optional year, for example "01 Aug 2025" or "01.Aug".
DAY_MONTH = re.compile(
    r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s./-]*" + MONTH + r"[\s.,/-]*(\d{4}|['\u2019]\d{2}(?!\d))?",
    re.IGNORECASE,
)
# A day range inside one month, for example "1-15 Aug" or "1st to 15th August".
DAY_RANGE = re.compile(
    r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s*(?:-|to|till|until)\s*(\d{1,2})(?:st|nd|rd|th)?[\s./-]*" + MONTH,
    re.IGNORECASE,
)
# Numeric date, for example "2025-08-01", "01/08/2025" or "14.08.25".
NUMERIC_DATE = re.compile(r"(?<!\d)(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})(?!\d)")
# Whole months with a year, for example "August 2025", "Dec/Jan 2026", "AUG '25" or "Aug-25".
MONTH_SPAN = re.compile(
    MONTH + r"(?:\s*(?:/|-|to|and|&)\s*" + MONTH + r")?"
    r"[\s.,/'\u2019-]*(\d{4}|(?<=['\u2019-])\d{2})(?!\d|[\s,]+\d{4})",
    re.IGNORECASE,
)
# Day before month, long, ISO and numeric (Indian and European documents), tried first.
DAY_FIRST = ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y", "%d %b, %Y", "%d %B, %Y")
# Month name before day, as in "Aug 14, 2025".
MONTH_FIRST = ("%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y")
# Two-digit years, then month before day ("08/14/2025") only when the first number cannot be a month.
LAST_TRIED = ("%d/%m/%y", "%d.%m.%y", "%d-%m-%y", "%m/%d/%Y")
# Date formats tried for a single date, in order.
DATE_FORMATS = DAY_FIRST + MONTH_FIRST + LAST_TRIED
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
    """Purpose:  Read every "day month [year]" date in a text; a part without a year borrows one.
    Inputs:   text - for example "01 Aug - 31 Aug 2025", "1-15 Aug 2025" or "15 Dec - 15 Jan 2026".
    Output:   the real dates in order.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Day, month and written year of every part.
    parts = written_parts(text)
    # Year of each part, written or borrowed.
    years = filled_years(parts)
    # One candidate date per part that has a year.
    dates = [safe_date(year, month, day) for (day, month, _), year in zip(parts, years, strict=True) if year]
    # Real dates only.
    return [item for item in dates if item]


def written_parts(text: str) -> list[tuple[int, int, int | None]]:
    """Purpose:  Read every "day month [year]" part of a text as numbers, with day ranges written out.
    Inputs:   text - for example "1-15 Aug 2025", read as "1 Aug - 15 Aug 2025".
    Output:   (day, month, year or None) per part, in the order written.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # A day range such as "1-15 Aug" written out as two dates, then every day-month-year part.
    found = DAY_MONTH.findall(DAY_RANGE.sub(r"\1 \3 - \2 \3", text or ""))
    # Day, month and written year as numbers.
    return [(int(day), month_number(name), full_year(year)) for day, name, year in found]


def full_year(text: str) -> int | None:
    """Purpose:  A written year as four digits.
    Inputs:   text - "2025", "'25", "25" or "".
    Output:   the year; two digits are in the 2000s; None for no year.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F05-1
    """
    # Digits only.
    digits = "".join(filter(str.isdigit, text))
    # No year written.
    if not digits:
        # Unknown.
        return None
    # Four digits as they are.
    return int(digits) + (0 if len(digits) > YEAR_SHORT else CENTURY)


def states_days(text: str) -> bool:
    """Purpose:  Say whether a shipment window names days, not only months.
    Inputs:   text - the window as written.
    Output:   True when at least one full date is written.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F05-1
    """
    # Day-month dates or numeric dates.
    return bool(day_month_dates(text) or numeric_dates(text))


def last_dated(parts: list[tuple[int, int, int | None]]) -> int | None:
    """Purpose:  The position of the last day-month part that has a written year.
    Inputs:   parts - (day, month, year or None) in the order written.
    Output:   the position, or None when no part has a year.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Positions of parts with a written year.
    dated = [index for index, part in enumerate(parts) if part[2]]
    # Last one, or None.
    return dated[-1] if dated else None


def filled_years(parts: list[tuple[int, int, int | None]]) -> list[int | None]:
    """Purpose:  Give each day-month part its year: the written one, else one borrowed (borrowed_year).
    Inputs:   parts - (day, month, year or None) in the order written.
    Output:   one year per part; all None when no part has a year.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Position of the last part with a written year.
    anchor = last_dated(parts)
    # No year anywhere: no part can be dated.
    if anchor is None:
        # Nothing borrowed.
        return [None] * len(parts)
    # Written years stay; the others borrow from the anchor.
    return [
        year or borrowed_year(month, index - anchor, parts[anchor])
        for index, (_, month, year) in enumerate(parts)
    ]


def borrowed_year(month: int, offset: int, anchor: tuple[int, int, int]) -> int:
    """Purpose:  The year of a part written without one, taken from the anchor part across a year end.
    Inputs:   month, offset - the part's month and position minus the anchor's; anchor - last dated part.
    Output:   the year: one less for a later month before the anchor ("15 Dec - 15 Jan 2026"), one more
              for an earlier month after it ("15 Dec 2025 - 15 Jan"), else the anchor's year.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Anchor month and year.
    _, anchor_month, year = anchor
    # Before the anchor, a later month is in the year before.
    if offset < 0 and month > anchor_month:
        # Previous year.
        return year - 1
    # After the anchor, an earlier month is in the next year.
    if offset > 0 and month < anchor_month:
        # Next year.
        return year + 1
    # Same year.
    return year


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


def numeric_dates(text: str) -> list[date]:
    """Purpose:  Read every numeric date in a text, such as "2025-08-01" or "01/08/2025".
    Inputs:   text - for example "2025-08-01 - 2025-08-31".
    Output:   the real dates in order.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Each numeric date read in a known format.
    found = [known_format_date(token) for token in NUMERIC_DATE.findall(text or "")]
    # Real dates only.
    return [item for item in found if item]


def month_window(text: str) -> tuple[date | None, date | None]:
    """Purpose:  Read a window written as whole months: 1st of the first month to last day of the last.
    Inputs:   text - for example "August 2025", "Aug/Sep 2025" or "Dec/Jan 2026".
    Output:   (first day, last day); (None, None) when no month with a year is written.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Month spans with their year.
    spans = MONTH_SPAN.findall(text or "")
    # No month with a year.
    if not spans:
        # Not readable.
        return None, None
    # First span (month, month it runs to, year) and last span.
    (first, upto, first_year), (last_from, last, last_year) = spans[0], spans[-1]
    # A first month later than the month it runs to is in the year before ("Dec/Jan 2026").
    start_year = full_year(first_year) - (month_number(first) > month_number(upto or first))
    # Last month and its year.
    end_month, end_year = month_number(last or last_from), full_year(last_year)
    # First day and last day.
    return date(start_year, month_number(first), 1), date(
        end_year, end_month, monthrange(end_year, end_month)[1]
    )


def date_window(text: str) -> tuple[date | None, date | None]:
    """Purpose:  Read a shipment window as first and last day.
    Inputs:   text - for example "01 Aug - 31 Aug 2025 (both dates included)", "1-15 Aug 2025",
              "2025-08-01 - 2025-08-31" or "August 2025".
    Output:   (first day, last day); (None, None) when not readable.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Day-month dates first, then numeric dates.
    dates = day_month_dates(text) or numeric_dates(text)
    # No single dates: try whole months.
    if not dates:
        # Month window or (None, None).
        return month_window(text)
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
    Inputs:   text - for example "14 August 2025", "2025-08-14", "Aug 14, 2025" or "14.08.25";
              "08/04/2025" is 8 April (day first), "08/14/2025" is 14 August (14 cannot be a month).
    Output:   the date, or None when not readable.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Clean ordinal suffixes such as "14th".
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", (text or "").strip())
    # Known formats first, then the day-month reader.
    return known_format_date(cleaned) or next(iter(day_month_dates(cleaned)), None)
