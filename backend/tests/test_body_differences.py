"""Module: tests / email body against attached file.
Checks that the same amount written differently is no difference, and that a real one still is.
Scope: BRD S1-D01; default Q2
"""

import pytest

from apps.extraction.differences import differs

# Field, file value, body value, expected answer.
CASES = [
    ("price", "USD 1174.00 PMT", "USD 1,174.00 PMT", False),
    ("quantity", "5000 MT. (FIVE THOUSAND METRIC TONS)", "5,000 MT", False),
    ("quantity", "5000 MT. (FIVE THOUSAND) (+/-2% SELLERS OPTION)", "5,000 MT", False),
    ("quantity", "5000 MT +/-2%", "5,000 MT +/-5%", True),
    ("quantity", "5000 MT +/-2.5%", "5,000 MT +/- 2.50 %", False),
    ("quantity", "5000 MT", "", False),
    ("quantity", "5000 MT", "6,000 MT", True),
    ("quantity", "5000 MT", "5,000 KG", True),
    ("quantity", "5000 MT", "5,000 to 6,000 MT", True),
    ("price", "USD 1174.00 PMT", "EUR 1,174.00 PMT", True),
    ("origin", "Argentina", "Brazil", True),
]


@pytest.mark.parametrize(("key", "file_value", "body_value", "expected"), CASES)
def test_only_real_differences_count(key, file_value, body_value, expected):
    """Purpose:  Amounts compare by number, unit and currency; text compares as text.
    Inputs:   key, file_value, body_value, expected - one case.
    Output:   none.
    Errors:   AssertionError on a wrong answer.
    Security: none.
    Scope:    default Q2
    """
    # One case.
    assert differs(key, file_value, body_value) is expected
