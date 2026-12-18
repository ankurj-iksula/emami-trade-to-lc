"""Module: trades / what a pending revision changes.
Compares the held reading of a revised TC or contract with the current reading of that document,
field by field, as the user sees the values: trimmed text, and numbers compared as numbers when both
sides are plain numbers. Only the fields that differ are listed, with the labels the screen shows.
Scope: BRD S1-A01, S2-D02; defaults Q1 and Q5 in docs/OPEN_QUESTIONS.md
"""

import re
from decimal import Decimal

from apps.extraction.models import ExtractedField

# A plain number as a user types it: optional sign, thousands commas and decimals.
PLAIN_NUMBER = re.compile(r"^[+-]?\d[\d,]*(\.\d+)?$")


def shown(text: str) -> str:
    """Purpose:  A field value as the user sees it.
    Inputs:   text - the stored value.
    Output:   the value with outer spaces removed.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Outer spaces do not show.
    return (text or "").strip()


def as_number(text: str) -> Decimal | None:
    """Purpose:  The number a value holds when it is a plain number.
    Inputs:   text - a shown value.
    Output:   the number, or None when the value is not a plain number.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Only plain numbers, for example "5,000" or "1174.00".
    if not PLAIN_NUMBER.match(text):
        # Text.
        return None
    # Commas are thousands separators; the pattern above makes the rest a valid number.
    return Decimal(text.replace(",", ""))


def same(old: str, new: str) -> bool:
    """Purpose:  Tell whether two shown values are the same for the user.
    Inputs:   old, new - shown values.
    Output:   True when equal as numbers (both plain numbers) or as text.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Both sides as numbers, when they are.
    numbers = (as_number(old), as_number(new))
    # Numbers compare as numbers.
    if None not in numbers:
        # 5,000 equals 5000.00.
        return numbers[0] == numbers[1]
    # Text compares as text.
    return old == new


def fields_by_reading(reading_ids: tuple[int | None, int]) -> dict[int, dict[str, ExtractedField]]:
    """Purpose:  The fields of two readings in one query, by reading and key.
    Inputs:   reading_ids - (current reading id, held reading id).
    Output:   reading id to {key: field}, in screen order.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Both readings' fields at once, in screen order.
    rows = ExtractedField.objects.filter(extraction_id__in=reading_ids).order_by("extraction_id", "position")
    # Empty map per reading so a reading without fields still compares.
    found: dict[int, dict[str, ExtractedField]] = {pk: {} for pk in reading_ids}
    # Group by reading.
    for row in rows:
        # One field.
        found[row.extraction_id][row.key] = row
    # Grouped.
    return found


def change_of(key: str, old: ExtractedField | None, new: ExtractedField | None) -> dict | None:
    """Purpose:  One changed field in the screen shape, or None when it did not change.
    Inputs:   key - the field key; old - the current field; new - the held field (either may be None).
    Output:   {"key", "label", "from", "to"}; empty values are null.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Values as the user sees them; the edited value wins on the current reading.
    before, after = value_of(old), value_of(new)
    # Unchanged fields are left out.
    if same(before, after):
        # Nothing to show.
        return None
    # Screen shape, with the label the screen shows for the field.
    return {"key": key, "label": (new or old).label, "from": before or None, "to": after or None}


def value_of(field: ExtractedField | None) -> str:
    """Purpose:  The shown value of a field, or "" when the reading has no such field.
    Inputs:   field - the field or None.
    Output:   the trimmed value; the edited value wins.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Missing fields read as empty.
    return shown(field.final_value) if field else ""


def changes_between(current_id: int | None, held_id: int) -> list[dict]:
    """Purpose:  Every field whose held value differs from the current one, in screen order.
    Inputs:   current_id - the current reading of the document, or None; held_id - the held reading.
    Output:   list of {"key", "label", "from", "to"}; empty when nothing differs.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5 (one query whatever the number of fields)
    """
    # Fields of both readings.
    found = fields_by_reading((current_id, held_id))
    # Current and held fields by key.
    old, new = found.get(current_id, {}), found[held_id]
    # Held fields first, then fields only the current reading has.
    keys = list(new) + [key for key in old if key not in new]
    # Changed fields only.
    return [row for key in keys if (row := change_of(key, old.get(key), new.get(key)))]
