"""Module: vessels / follow-up emails a user forwarded.
A colleague may forward a discharge or ETA email to the trade mailbox. The original sender and date
are read from the forwarded header block ("From:", then "Sent:" or "Date:"); when no date can be
read, the forward date is used and the event is marked. A forwarded email never links on its own.
Scope: BRD S3-M03; default Q-S3-M03-1
"""

import re
from dataclasses import dataclass
from datetime import datetime, time

from django.utils import timezone

from apps.trades.values import day_month_dates, known_format_date, numeric_dates
from apps.vessels.figures import MONTH_FIRST

# A subject that was forwarded, also behind "RE:".
FORWARD_SUBJECT = re.compile(r"^\s*(?:re\s*:\s*)*(?:fw|fwd)\s*:", re.IGNORECASE)
# Marker lines mail programs put above a forwarded message.
FORWARD_MARK = re.compile(
    r"^[\s>*-]*(?:forwarded message|begin forwarded message)", re.IGNORECASE | re.MULTILINE
)
# The original sender line of a header block.
FROM_LINE = re.compile(r"^[ \t>*]*from[ \t*]*:[ \t*]*(.+?)[ \t*\r]*$", re.IGNORECASE | re.MULTILINE)
# The date line of a header block.
DATE_LINE = re.compile(r"^[ \t>*]*(?:sent|date)[ \t*]*:[ \t*]*(.+?)[ \t*\r]*$", re.IGNORECASE | re.MULTILINE)
# Address inside a sender line.
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Time of day, for example "10:15" or "10:15 AM".
CLOCK = re.compile(r"(?<!\d)(\d{1,2}):([0-5]\d)(?::\d{2})?\s*(am|pm)?", re.IGNORECASE)
# Characters of a header block after its "From:" line.
BLOCK_CHARS = 400
# Hours of half a day and of a full day.
HALF_DAY, FULL_DAY = 12, 24
# Longest sender kept.
SENDER_MAX = 254


@dataclass(frozen=True)
class Original:
    """Who sent the forwarded email first, and when."""

    # Address, else the name as written; "" when not readable.
    sender: str
    # Moment sent; None when not readable.
    sent_at: datetime | None


def is_forwarded(subject: str, body: str) -> bool:
    """Purpose:  Say whether an email is a forward.
    Inputs:   subject, body - of the email as received.
    Output:   True for a forward subject or a forwarded-message marker.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Either sign is enough.
    return bool(FORWARD_SUBJECT.search(subject or "") or FORWARD_MARK.search(body or ""))


def original_of(body: str) -> Original:
    """Purpose:  Read the original sender and date from a forwarded body.
    Inputs:   body - the body as received.
    Output:   the Original; an unreadable part is empty.
    Errors:   none.
    Security: display only; the original sender is never used to decide a right or a link.
    Scope:    default Q-S3-M03-1
    """
    # First header block.
    line = FROM_LINE.search(body or "")
    # None in the text.
    if line is None:
        # Nothing readable.
        return Original("", None)
    # Address in the line, if any.
    address = ADDRESS.search(line.group(1))
    # Date line close below.
    date_line = DATE_LINE.search(body[line.end() : line.end() + BLOCK_CHARS])
    # Address or name, and the date.
    return Original(
        (address.group() if address else line.group(1))[:SENDER_MAX],
        moment_of(date_line.group(1)) if date_line else None,
    )


def moment_of(text: str) -> datetime | None:
    """Purpose:  Read the date and time of a header line.
    Inputs:   text - for example "Monday, 22 September 2025 10:15 AM" or "Sep 22, 2025 at 10:15".
    Output:   the moment in the server's time zone; None when no date is readable.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Month-first dates, as some mail programs write them.
    month_first = [known_format_date(found) for found in MONTH_FIRST.findall(text)]
    # First date that is real, in any way of writing.
    day = next(filter(None, [*month_first, *day_month_dates(text), *numeric_dates(text)]), None)
    # Date with its time, or None.
    return timezone.make_aware(datetime.combine(day, clock_of(text))) if day else None


def clock_of(text: str) -> time:
    """Purpose:  Read the time of day in a header line.
    Inputs:   text - the line.
    Output:   the time; midnight when none is written.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Hours and minutes.
    found = CLOCK.search(text)
    # None written.
    if found is None:
        # Start of the day.
        return time()
    # Hour on the 24-hour clock.
    hour = full_hour(int(found.group(1)), (found.group(3) or "").lower())
    # A real time, else the start of the day.
    return time(hour, int(found.group(2))) if hour < FULL_DAY else time()


def full_hour(hour: int, half: str) -> int:
    """Purpose:  Turn an hour of the 12-hour clock into the 24-hour clock.
    Inputs:   hour - as written; half - "am", "pm" or "" for a 24-hour time.
    Output:   the hour from 0.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Already on the 24-hour clock.
    if not half:
        # As written.
        return hour
    # Afternoon hours follow noon; 12 am is midnight.
    return hour % HALF_DAY + (HALF_DAY if half == "pm" else 0)
