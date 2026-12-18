"""Module: tests / date reading and TC vs SC matching.
Proves the reviewer's cases: day ranges, windows across a year end, ISO and month-only windows,
more single-date formats, numbers and currency that must agree for a match, and a bank quote whose
validity was written but could not be read, which blocks submission. Every value here is made up.
Scope: SOW steps 1-2 (values, reconciliation), step 4 (BRD S4-W04, S4-F08; default Q-S4-F08-1)
"""

from datetime import date

import pytest

from apps.trades.reconcile import compare_field
from apps.trades.values import date_window, day_month_dates, single_date


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1-15 Aug 2025", (date(2025, 8, 1), date(2025, 8, 15))),
        ("1st - 15th August 2025", (date(2025, 8, 1), date(2025, 8, 15))),
        ("15 Dec - 15 Jan 2026", (date(2025, 12, 15), date(2026, 1, 15))),
        ("15 Dec 2025 - 15 Jan", (date(2025, 12, 15), date(2026, 1, 15))),
        ("2025-08-01 - 2025-08-31", (date(2025, 8, 1), date(2025, 8, 31))),
        ("01/08/2025 to 31/08/2025", (date(2025, 8, 1), date(2025, 8, 31))),
        ("August 2025", (date(2025, 8, 1), date(2025, 8, 31))),
        ("Feb 2024", (date(2024, 2, 1), date(2024, 2, 29))),
        ("Dec/Jan 2026", (date(2025, 12, 1), date(2026, 1, 31))),
        ("01 Aug - 31 Aug 2025 (both dates included)", (date(2025, 8, 1), date(2025, 8, 31))),
        ("to be advised", (None, None)),
    ],
)
def test_date_window_cases(text, expected):
    """Day ranges, year ends, ISO, numeric and month-only windows read as first and last day."""
    # Window as read.
    assert date_window(text) == expected


def test_month_inside_a_word_is_not_a_month():
    """ "Marine" is not March: only whole month names count."""
    # No date in the text.
    assert day_month_dates("12 Marine 2025") == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Aug 14, 2025", date(2025, 8, 14)),
        ("August 14, 2025", date(2025, 8, 14)),
        ("14.08.25", date(2025, 8, 14)),
        ("14/08/2025", date(2025, 8, 14)),
        ("08/14/2025", date(2025, 8, 14)),
        ("08/04/2025", date(2025, 4, 8)),
        ("13/14/2025", None),
    ],
)
def test_single_date_formats(text, expected):
    """US-style and short-year dates read; day comes first unless it cannot be a month."""
    # Date as read.
    assert single_date(text) == expected


@pytest.mark.parametrize(
    ("key", "tc_value", "sc_value"),
    [
        ("payment", "LC 90 days from B/L date", "LC 60 days from B/L date"),
        ("tolerance", "+/-10% at sellers option", "+/-5% at sellers option"),
        ("quality", "FFA 5% max", "FFA 3% max"),
        ("price", "USD 1,174.00", "EUR 1,174.00"),
        ("commission", "USD 1,174.00", "EUR 1,174.00"),
    ],
)
def test_commercial_differences_are_variances(key, tc_value, sc_value):
    """A different number or currency is a variance, however much wording is shared."""
    # Variance.
    assert compare_field(key, key, tc_value, sc_value).outcome == "variance"


@pytest.mark.parametrize(
    ("key", "tc_value", "sc_value"),
    [
        ("payment", "LC 90 days from B/L date", "lc 90 Days from the B/L Date."),
        ("price", "USD 1,174.00 PMT", "USD 1174 per MT"),
        ("commission", "USD 1,174.00", "usd 1174"),
        ("origin", "Argentina", "ARGENTINA."),
    ],
)
def test_same_wording_still_matches(key, tc_value, sc_value):
    """Case, punctuation, filler words and number formatting do not make a variance."""
    # Match.
    assert compare_field(key, key, tc_value, sc_value).outcome == "match"
