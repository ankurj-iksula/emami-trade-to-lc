"""Module: tests / value parsing and TC vs SC comparison.
Pure-function tests for the readers of numbers, dates and windows, and the field comparison.
Scope: SOW steps 1-2
"""

from datetime import date
from decimal import Decimal

import pytest

from apps.trades.currency import currency_in
from apps.trades.reconcile import compare_field
from apps.trades.values import currency_of, date_window, first_number, single_date


@pytest.mark.parametrize(
    ("text", "expected"),
    [("5,000 MT (+/-2%)", Decimal("5000")), ("USD 1,174.00 PMT", Decimal("1174.00")), ("none", None)],
)
def test_first_number(text, expected):
    """The first number is read with separators removed."""
    # Parsed value.
    assert first_number(text) == expected


def test_currency_defaults_to_usd():
    """Currency comes from the text, USD when none is written."""
    # Written and default.
    assert (currency_of("EUR 10"), currency_of("10 per MT")) == ("EUR", "USD")


@pytest.mark.parametrize(
    "text",
    [
        "01 Aug - 31 Aug 2025 (both dates included)",
        "01.Aug 2025 - 31.Aug 2025",
        "1st August to 31st August 2025",
    ],
)
def test_shipment_window_formats(text):
    """Common window formats give the same first and last day."""
    # Same window every time.
    assert date_window(text) == (date(2025, 8, 1), date(2025, 8, 31))


def test_single_date_formats():
    """Long and ISO dates both read."""
    # Two formats.
    assert single_date("14th August 2025") == single_date("2025-08-14") == date(2025, 8, 14)


def test_compare_outcomes():
    """Each outcome comes out for the right case."""
    # Same quantity, different wording.
    assert compare_field("quantity", "Quantity", "5,000 MT", "5,000.000 Metric Tonnes").outcome == "match"
    # Different origin.
    assert compare_field("origin", "Origin", "Argentina", "Brazil").outcome == "variance"
    # Only in the contract.
    assert compare_field("arbitration", "Arbitration", "", "FOSFA").outcome == "new"
    # Only in the confirmation.
    assert compare_field("commission", "Commission", "USD 1 PMT", "").outcome == "missing"


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("THB 41,500 per MT", "THB"),
        ("1,174.00 MYR PMT", "MYR"),
        ("1174 usd/mt", "USD"),
        ("US$ 1,174", "USD"),
        ("$ 1,174", None),
        ("1,174 per MT", None),
        ("1,174 per MT, CAD at sight", None),
        ("CAD 1,600 per MT", "CAD"),
        ("XYZ 1,174", None),
    ],
)
def test_any_iso_currency_is_recognised(text, code):
    """Every ISO 4217 code is read; an unknown or missing currency stays unknown (Q-S5-F10-1)."""
    # Asked directly: unknown stays unknown. Asked with a default: the default fills the gap.
    assert (currency_in(text), currency_of(text)) == (code, code or "USD")
