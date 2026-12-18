"""Module: trades / shipment period of a contract.
A contract often states its shipment period on one line ("05 Jan 2027 - 31 Jan 2027"). The reader
then puts the whole line in "Shipment from" and leaves "Latest shipment date" empty. This module
splits such a line into its first and last day, so the LC draft gets a latest shipment date (44C).
A window that names only a month ("AUG '25") becomes the first and last day of that month, marked as
worked out, so a user confirms it.
Scope: BRD S1-F05, S2-A01, S5-F01; default Q-S1-F05-1
"""

from apps.extraction.models import ExtractedField, Extraction
from apps.trades.values import date_window, states_days

# The two contract terms.
FIRST, LAST = "shipmentFrom", "latestShipment"
# How a split date is written.
DAY = "%d %b %Y"


def two_days(text: str) -> tuple[str, str] | None:
    """Purpose:  The first and last day of a shipment period.
    Inputs:   text - the period as written.
    Output:   (first day, last day) as "05 Jan 2027", or None for one date or no date.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01
    """
    # Both ends of the period.
    first, last = date_window(text)
    # One date is not a period.
    if first is None or first == last:
        # Nothing to split.
        return None
    # As text.
    return first.strftime(DAY), last.strftime(DAY)


def split_period(extraction: Extraction) -> None:
    """Purpose:  Split a period read into "Shipment from" over the two shipment terms of a new reading.
    Inputs:   extraction - a new contract reading.
    Output:   none; the two fields are saved.
    Errors:   none.
    Security: OWASP A04 - a latest shipment date the contract states itself is never replaced.
    Scope:    BRD S2-A01, S5-F01
    """
    # The two terms by key.
    terms = {term.key: term for term in extraction.fields.filter(key__in=(FIRST, LAST))}
    # Both needed, with the last day still empty.
    if terms.keys() != {FIRST, LAST} or terms[LAST].final_value:
        # Nothing to split.
        return
    # Both days, when the line is a period.
    days = two_days(terms[FIRST].final_value)
    # One date or none.
    if days is not None:
        # First and last day on their own terms.
        fill(terms[FIRST], terms[LAST], days)


def propose_window(extraction: Extraction, key: str) -> None:
    """Purpose:  Turn a month-only shipment window of a TC into its first and last day, for confirmation.
    Inputs:   extraction - a new TC reading; key - the window's field key.
    Output:   none; the field is saved.
    Errors:   none.
    Security: OWASP A04 - the dates are marked as worked out and never count as checked by themselves.
    Scope:    BRD S1-F05; default Q-S1-F05-1
    """
    # The window as read.
    window = extraction.fields.filter(key=key).first()
    # Both days, when it can be read as a period.
    days = two_days(window.extracted_value) if window else None
    # A window that names its days stays as written.
    if days is None or states_days(window.extracted_value):
        # Nothing to work out.
        return
    # Marked first, with the text as written.
    mark_worked(window, window.extracted_value)
    # Proposed days.
    window.extracted_value = " - ".join(days)
    # Save.
    window.save()


def mark_worked(term: ExtractedField, written: str) -> None:
    """Purpose:  Mark a term as worked out when the document names only a month, and keep that text.
    Inputs:   term - the field, changed in memory; written - the text in the document.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F05-1
    """
    # Only a month.
    if not states_days(written):
        # Marked, with the original text as the hint the screen shows.
        term.worked, term.source_hint = True, f'Written as "{written}"'[:120]


def fill(first: ExtractedField, last: ExtractedField, days: tuple[str, str]) -> None:
    """Purpose:  Write the two days, and the two days of a different period in the email body.
    Inputs:   first, last - the two terms; days - (first day, last day).
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01; default Q2 (a different body value is shown)
    """
    # Both were read from the same line, so they are equally certain.
    last.confidence, last.source_hint = first.confidence, first.source_hint
    # Only a month was written: the days are worked out (the last day first, from the same text).
    mark_worked(last, first.extracted_value)
    # The first day.
    mark_worked(first, first.extracted_value)
    # Days of the body's own period, if it states another one.
    body = two_days(first.body_value) or (first.body_value, "")
    # Each term with its day.
    for term, day, other in zip((first, last), days, body, strict=True):
        # Value as read; a body value only when it differs.
        term.extracted_value, term.body_value = day, "" if other == day else other
        # Save.
        term.save()
