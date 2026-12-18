"""Module: extraction / email body against attached file.
Finds the fields where the email body says something else than the attached file. Quantity and price are
compared as numbers, so "5000 MT" equals "5,000 MT"; a different number, unit or currency still counts.
Scope: BRD S1-D01; default Q2 (the file wins, a different body value is shown)
"""

import re
from decimal import Decimal

# Fields whose value is a number with a unit or a currency.
NUMBER_KEYS = frozenset({"quantity", "price"})
# A number with optional thousands commas and decimals, but not a percentage.
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?(?![\d.,]*\s*%)")
# A percentage, for example the "2" of "+/-2%".
PERCENT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*%")
# A word of letters, for example "MT" or "USD".
WORD = re.compile(r"[a-z]+")


def body_differences(files: dict, body: dict) -> dict[str, str]:
    """Purpose:  Body values that say something else than the file value of the same field.
    Inputs:   files, body - readings by key.
    Output:   dict key -> body value.
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # File value of each key ("" when the file has none).
    file_values = {key: reading.value for key, reading in files.items()}
    # Both sides read and saying something different.
    return {
        key: reading.value
        for key, reading in body.items()
        if differs(key, file_values.get(key, ""), reading.value)
    }


def differs(key: str, file_value: str, body_value: str) -> bool:
    """Purpose:  Say whether a body value says something else than a file value.
    Inputs:   key - field key; file_value, body_value - the two readings ("" when not read).
    Output:   True when both are read and do not say the same.
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # One side was not read: nothing to compare.
    if not (file_value and body_value):
        # No difference.
        return False
    # Spacing and case never count.
    if same_text(file_value) == same_text(body_value):
        # Same text.
        return False
    # Numbers get a second look; any other text is different.
    return not (key in NUMBER_KEYS and same_amount(file_value, body_value))


def same_amount(left: str, right: str) -> bool:
    """Purpose:  Say whether two amounts are the same apart from how they are written.
    Inputs:   left, right - values such as "5000 MT. (FIVE THOUSAND)" and "5,000 MT".
    Output:   True when the numbers and any percentages agree and one side has all unit words of the other.
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # Percentages of both sides; tolerance has its own field, so one side may leave it out.
    left_percent, right_percent = (numbers(text, PERCENT) for text in (left, right))
    # Both give one and they disagree.
    if left_percent and right_percent and left_percent != right_percent:
        # "+/-2%" is not "+/-5%".
        return False
    # Numbers in the order written.
    if numbers(left) != numbers(right) or not numbers(left):
        # A real difference, or no number at all.
        return False
    # Unit and currency words of both sides.
    left_words, right_words = (set(WORD.findall(text.lower())) for text in (left, right))
    # The shorter text adds nothing new: "5000 KG" is not "5,000 MT".
    return left_words <= right_words or right_words <= left_words


def numbers(text: str, pattern: re.Pattern = NUMBER) -> list[Decimal]:
    """Purpose:  Every number in a text, without thousands commas.
    Inputs:   text - a value; pattern - NUMBER, or PERCENT for the percentages.
    Output:   the numbers in order; "1174.00" equals "1,174".
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # The pattern only matches valid numbers once the commas are gone.
    return [Decimal(found.replace(",", "")) for found in pattern.findall(text)]


def same_text(value: str) -> str:
    """Purpose:  A value with spacing and case removed, for comparing two readings.
    Inputs:   value - text.
    Output:   the normalised text.
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # Lower case, single spaces.
    return " ".join(value.lower().split())
