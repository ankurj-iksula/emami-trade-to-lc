"""Module: trades / TC vs SC field comparison.
Pure comparison of the Trade Confirmation values with the Sales Contract values, field by field.
Numbers are compared as numbers, dates as dates, and text by meaning-bearing words, so
"5,000 MT" matches "5,000.000 Metric Tonnes" and a different origin shows as a variance.
Scope: SOW step 2 (reconciliation)
"""

import re
from dataclasses import dataclass

from apps.trades.values import date_window, first_number

# Fields compared as numbers.
NUMBER_KEYS = frozenset({"quantity", "price"})
# Fields compared as date windows.
WINDOW_KEYS = frozenset({"shipment_window", "shipment"})
# Reference numbers differ by design (broker's TC number vs seller's contract number).
INFO_ONLY_KEYS = frozenset({"contract_no", "contractNo"})
# Words ignored in text comparison.
FILLER_WORDS = frozenset(
    [
        "the",
        "of",
        "and",
        "in",
        "at",
        "to",
        "for",
        "a",
        "an",
        "per",
        "mt",
        "pmt",
        "ltd",
        "pte",
        "sarl",
        "limited",
        "inc",
        "co",
        "bulk",
        "grade",
    ]
)
# Share of shared words needed for two texts to match.
WORD_MATCH_SHARE = 0.6


@dataclass(frozen=True)
class Line:
    """One compared field."""

    # Field key.
    key: str
    # Label on screen.
    label: str
    # Confirmation value.
    tc_value: str
    # Contract value.
    sc_value: str
    # match, variance, new or missing.
    outcome: str
    # Short reason.
    note: str = ""


def words(text: str) -> set[str]:
    """Purpose:  Reduce a text to its meaning-bearing words.
    Inputs:   text - a field value.
    Output:   set of lower-case words without filler.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Letters and digits only.
    return {word for word in re.findall(r"[a-z0-9]+", (text or "").lower()) if word not in FILLER_WORDS}


def same_text(left: str, right: str) -> bool:
    """Purpose:  Say whether two texts say the same thing.
    Inputs:   left, right - field values.
    Output:   True when most words of the shorter text appear in the longer one.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Word sets of both sides.
    left_words, right_words = words(left), words(right)
    # The shorter side must be mostly inside the longer side.
    smaller = min(left_words, right_words, key=len)
    # Empty after filler removal: compare raw text.
    if not smaller:
        # Raw comparison.
        return left.strip().lower() == right.strip().lower()
    # Share of shared words.
    return len(left_words & right_words) / len(smaller) >= WORD_MATCH_SHARE


def same_value(key: str, left: str, right: str) -> bool:
    """Purpose:  Compare two values the right way for their field.
    Inputs:   key - field key; left, right - values.
    Output:   True when they match.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Numbers as numbers.
    if key in NUMBER_KEYS:
        # Equal numbers, ignoring units and formatting.
        return first_number(left) is not None and first_number(left) == first_number(right)
    # Windows as dates.
    if key in WINDOW_KEYS:
        # Same first and last day.
        return date_window(left) == date_window(right) and date_window(left) != (None, None)
    # Everything else as text.
    return same_text(left, right)


def compare_field(key: str, label: str, tc_value: str, sc_value: str) -> Line:
    """Purpose:  Compare one field and give the outcome.
    Inputs:   key, label - field; tc_value, sc_value - the two values (empty when absent).
    Output:   the compared line.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Only in the contract.
    if not tc_value:
        # New field.
        return Line(key, label, tc_value, sc_value, "new", "Only in the contract.")
    # Only in the confirmation.
    if not sc_value:
        # Missing field.
        return Line(key, label, tc_value, sc_value, "missing", "Not found in the contract.")
    # Reference numbers are shown, not judged.
    if key in INFO_ONLY_KEYS or same_value(key, tc_value, sc_value):
        # Match.
        return Line(key, label, tc_value, sc_value, "match")
    # Different values.
    return Line(
        key,
        label,
        tc_value,
        sc_value,
        "variance",
        f"{label} differs between the confirmation and the contract.",
    )


def field_order(tc_values: dict[str, str], labels: dict[str, str]) -> list[str]:
    """Purpose:  List field keys in screen order, then any extra confirmation keys.
    Inputs:   tc_values - confirmation values by key; labels - contract labels in screen order.
    Output:   the keys to compare.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Contract order first, extra confirmation fields after.
    return list(labels) + [key for key in tc_values if key not in labels]


def compare(tc_values: dict[str, str], sc_values: dict[str, str], labels: dict[str, str]) -> list[Line]:
    """Purpose:  Compare every field present in either document.
    Inputs:   tc_values, sc_values - values by key; labels - label by key, in screen order.
    Output:   one line per field that has a value on either side.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Every field, compared.
    lines = [
        compare_field(key, labels.get(key, key), tc_values.get(key, ""), sc_values.get(key, ""))
        for key in field_order(tc_values, labels)
    ]
    # Drop fields empty on both sides.
    return [line for line in lines if line.tc_value or line.sc_value]
