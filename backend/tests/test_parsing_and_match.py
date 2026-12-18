"""Module: tests / date reading, TC vs SC matching and unreadable quote validity.
Proves the reviewer's cases: day ranges, windows across a year end, ISO and month-only windows,
more single-date formats, numbers and currency that must agree for a match, and a bank quote whose
validity was written but could not be read, which blocks submission. Every value here is made up.
Scope: SOW steps 1-2 (values, reconciliation), step 4 (BRD S4-W04, S4-F08; default Q-S4-F08-1)
"""

from datetime import date
from decimal import Decimal

import pytest

from apps.core.errors import InvalidTransition
from apps.extraction import review
from apps.extraction.models import ExtractedField, Extraction
from apps.financing import approval
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.split_checks import split_open
from apps.financing.terms import from_reading
from apps.mailbox.models import DocumentKind
from apps.masters.models import Bank
from apps.trades.models import Stage, Trade
from apps.trades.reconcile import compare_field
from apps.trades.values import date_window, day_month_dates, single_date
from apps.vessels.models import VesselNomination

# Sentence shown when the validity of Test Bank A's quote could not be read.
UNREAD = "The validity date of Test Bank A's quote could not be read. Enter it by hand."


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


def store_reply(line: BankAllocation, validity: str) -> BankQuote:
    """Purpose:  Store a bank reply with a funding code and the given validity text on a line.
    Inputs:   line - the allocation line; validity - the validity as the bank wrote it.
    Output:   the quote, stored the way a reply is stored (terms read, unreadable ones empty).
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The reading of the reply.
    reading = Extraction.objects.create(kind=DocumentKind.BANK_QUOTE, reader="email_body")
    # Its fields.
    for position, (key, value) in enumerate({"funding_code": "FC-T-1", "valid_until": validity}.items()):
        # One field.
        ExtractedField.objects.create(
            extraction=reading, key=key, label=key, position=position, extracted_value=value, confidence=0.9
        )
    # Terms read from the reply.
    return BankQuote.objects.create(
        allocation=line, extraction=reading, **from_reading(review.values_of(reading))
    )


@pytest.fixture
def step_4(db):
    """Purpose:  A trade at Step 4 with Test Bank A carrying the whole quantity.
    Inputs:   db - database access.
    Output:   (trade, request, allocation line).
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # 5,000 MT at Step 4.
    trade = Trade.objects.create(stage=Stage.FINANCING, quantity_mt=Decimal(5000), tolerance="+/- 2%")
    # Approved vessel.
    vessel = VesselNomination.objects.create(trade=trade, vessel_name="MT TEST", status="approved")
    # Request for that vessel.
    request = FinancingRequest.objects.create(trade=trade, nomination=vessel)
    # Whole quantity on one bank.
    line = BankAllocation.objects.create(
        request=request, bank=Bank.objects.create(name="Test Bank A"), allocated_mt=Decimal(5000)
    )
    # Ready.
    return trade, request, line


def test_unreadable_validity_blocks_submission(step_4, make_user):
    """A validity the bank wrote but that could not be read is not valid: submission is refused."""
    # Trade, request and line.
    trade, request, line = step_4
    # Reply with a misspelt month.
    quote = store_reply(line, "valid till 31st Agust 2999")
    # Nothing was guessed.
    assert quote.valid_until is None
    # Reason in plain words.
    assert UNREAD in split_open(trade, [request])
    # Submission refused with that reason.
    with pytest.raises(InvalidTransition) as refused:
        # Submit.
        approval.submit(trade, {}, make_user())
    # Same sentence.
    assert UNREAD in str(refused.value.message)


def test_validity_typed_by_hand_or_readable_clears_the_reason(step_4):
    """Entering the date by hand, or a validity that reads, leaves no validity reason."""
    # Trade, request and line.
    trade, request, line = step_4
    # Unreadable first.
    quote = store_reply(line, "valid till 31st Agust 2999")
    # Treasury types the date.
    quote.valid_until = date(2999, 8, 31)
    # Saved.
    quote.save()
    # No validity reason.
    assert UNREAD not in split_open(trade, [request])
    # A reply in a format that reads, replacing the quote.
    quote.delete()
    # Stored again.
    readable = store_reply(line, "Aug 31, 2999")
    # Read, and nothing to say about it.
    assert readable.valid_until == date(2999, 8, 31)
    # Only the terms this reply does not give are asked for (Q-S4-A04-2).
    assert split_open(trade, [request]) == [
        "Enter by hand for Test Bank A's quote: confirmation cost, reference rate."
    ]
