"""Module: trades / TC vs SC field comparison.
Pure comparison of the Trade Confirmation values with the Sales Contract values, field by field.
Numbers are compared as numbers, dates as dates, and text word by word, so "5,000 MT" matches
"5,000.000 Metric Tonnes" and "any origin except Paraguay" never matches "Paraguay". Only case,
punctuation, word order and filler words are ignored. A quantity is compared with its tolerance and a
price with its currency. There is no numeric allowance: a user decides every difference.
Scope: SOW step 2 (reconciliation); default Q4
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from apps.trades.values import NUMBER, currency_of, date_window, first_number

# Fields compared as numbers.
NUMBER_KEYS = frozenset({"price"})
# Who may use the tolerance; the other words of a quantity are units.
OPTION_WORDS = frozenset({"seller", "sellers", "buyer", "buyers"})
# Fields compared as date windows.
WINDOW_KEYS = frozenset({"shipment_window", "shipment"})
# Reference numbers differ by design (broker's TC number vs seller's contract number).
INFO_ONLY_KEYS = frozenset({"contract_no", "contractNo"})
# Said on a line with two reference numbers.
REFERENCE_NOTE = "The confirmation and the contract each carry their own number."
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
    # match, variance, new, missing or info.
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
    # Letters and digits; numbers are checked on their own (see numbers).
    return {
        word
        for word in re.findall(r"[a-z0-9]+", (text or "").lower())
        if not (word in FILLER_WORDS or word.isdigit())
    }


def numbers(text: str) -> set[Decimal]:
    """Purpose:  Every number in a text, so "1,174.00" and "1174" are the same number.
    Inputs:   text - a field value.
    Output:   set of numbers without thousands separators.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Separators dropped; Decimal("1174.00") equals Decimal("1174").
    return {Decimal(token.replace(",", "")) for token in NUMBER.findall(text or "")}


def same_text(left: str, right: str) -> bool:
    """Purpose:  Say whether two texts say the same thing.
    Inputs:   left, right - field values.
    Output:   True when every number and every meaning-bearing word is the same on both sides.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2; default Q4
    """
    # Every number must agree: "+/-10%" is not "+/-5%".
    if numbers(left) != numbers(right):
        # A real commercial difference.
        return False
    # Word sets of both sides.
    left_words, right_words = words(left), words(right)
    # Filler words only: the raw text decides.
    if not (left_words or right_words or numbers(left)):
        # Same text, ignoring case.
        return left.strip().lower() == right.strip().lower()
    # Same words.
    return left_words == right_words


def same_quantity(left: str, right: str) -> bool:
    """Purpose:  Compare two quantities with their tolerance, ignoring how the unit is written.
    Inputs:   left, right - for example "5,000 MT, 2% seller's option".
    Output:   True when the amount, every tolerance number and whose option it is are the same.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-F01; defaults Q4, Q-S2-F01-1
    """
    # Both sides read the same way.
    first, second = quantity_parts(left), quantity_parts(right)
    # An amount is written, and every part is the same.
    return first[0] is not None and first == second


def quantity_parts(text: str) -> tuple:
    """Purpose:  The parts of a quantity that carry meaning.
    Inputs:   text - a quantity with its tolerance.
    Output:   (amount, every number, whose option); "seller's" and "sellers" are the same word.
    Errors:   none.
    Security: none.
    Scope:    default Q4
    """
    # Amount first, then all numbers, then the option.
    return first_number(text), numbers(text), {word.rstrip("s") for word in words(text) & OPTION_WORDS}


def same_value(key: str, left: str, right: str) -> bool:
    """Purpose:  Compare two values the right way for their field.
    Inputs:   key - field key; left, right - values.
    Output:   True when they match.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Quantity with its tolerance.
    if key == "quantity":
        # Amount, tolerance and option.
        return same_quantity(left, right)
    # Numbers as numbers.
    if key in NUMBER_KEYS:
        # Equal numbers ignoring units and formatting; a price also in the same currency.
        return same_number(key, left, right)
    # Windows as dates.
    if key in WINDOW_KEYS:
        # Same first and last day.
        return date_window(left) == date_window(right) and date_window(left) != (None, None)
    # Everything else as text.
    return same_text(left, right)


def same_number(key: str, left: str, right: str) -> bool:
    """Purpose:  Say whether two values carry the same first number (and, for a price, the same currency).
    Inputs:   key - field key; left, right - values such as "USD 1,174.00 PMT" and "USD 1174 per MT".
    Output:   True when both have a number and it is the same; a price also needs the same currency,
              so "USD 1,174.00" is not "EUR 1,174.00" (no currency written reads as USD).
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # First number of the left side.
    number = first_number(left)
    # Only a price carries a currency.
    same_unit = key != "price" or currency_of(left) == currency_of(right)
    # Same unit, present and equal.
    return same_unit and number is not None and number == first_number(right)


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
    # Same value.
    if same_value(key, tc_value, sc_value):
        # Match.
        return Line(key, label, tc_value, sc_value, "match")
    # Different reference numbers are shown, not judged.
    if key in INFO_ONLY_KEYS:
        # For information, no decision needed.
        return Line(key, label, tc_value, sc_value, "info", REFERENCE_NOTE)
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
