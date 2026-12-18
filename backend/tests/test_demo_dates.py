"""Module: tests / demo dates and unread numbers.
Checks the arrival time of demo emails and that a number nobody read is sent empty, not as zero.
Scope: tooling; D26; ADR-001
"""

from datetime import UTC, datetime

from apps.core.demo import START, arrival
from apps.trades.detail import as_number


def test_arrival_uses_the_row_time_or_the_sample_clock():
    """Purpose:  A row with its own time keeps it; other rows count from the sample trade's start.
    Inputs:   none.
    Output:   none.
    Errors:   AssertionError on a wrong time.
    Security: none.
    Scope:    tooling; D26
    """
    # India time is kept as the same moment.
    assert arrival({"arrives": "2026-12-14T10:05:00+05:30"}) == datetime(2026, 12, 14, 4, 35, tzinfo=UTC)
    # The sample trade's first email.
    assert arrival({"minutes_after_start": 0}) == START


def test_unread_number_is_empty_not_zero():
    """Purpose:  The screen can tell "not found yet" from a real zero.
    Inputs:   none.
    Output:   none.
    Errors:   AssertionError when an empty value becomes a number.
    Security: none.
    Scope:    ADR-001
    """
    # Nothing read.
    assert as_number(None) is None
    # A real zero stays a zero.
    assert as_number(0) == 0.0
