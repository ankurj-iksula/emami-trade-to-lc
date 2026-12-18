"""Module: financing / labelled lines in a quote email.
Finds lines such as "Confirmation: Bank, rate" and puts them into one group for each LC.
Scope: decisions D34, D43
"""

import re

# Label of each value, as the request of the system and the emails of Emami write it.
LABELS = (
    ("line", r"LC\s*line|LC\s*ref(?:erence)?"),
    ("contract", r"(?:sales\s*)?contract(?:\s*(?:no\.?|number|ref(?:erence)?))?"),
    ("bank", r"LC\s*(?:opening|issuing)\s*bank|(?:opening|issuing)\s*bank|LC\s*bank"),
    ("amount", r"(?:LC\s*)?(?:amount|value)(?:\s*up\s*to)?"),
    ("qty", r"quantity|qty"),
    ("supplier", r"suppliers?(?:\s*name)?|beneficiary|seller"),
    ("vessel", r"vessel(?:\s*name)?(?:\s*/\s*shipment\s*period)?"),
    ("conf", r"confirmation(?:\s*(?:cost|charges?|rate))?"),
    ("interim", r"(?:interim(?:\s*funding)?|discounting)(?:\s*(?:cost|rate))?"),
    ("ra", r"RA(?:\s*funding)?(?:\s*rate)?"),
    ("valid", r"(?:quote\s*)?valid(?:ity|\s*until|\s*till|\s*upto|\s*up\s*to)"),
    ("code", r"funding\s*code"),
)
# One labelled line: the label, something in brackets, a separator and the value.
ROW = re.compile(
    r"^[\s>*|-]*(?:"
    + "|".join(f"(?P<{key}>{words})" for key, words in LABELS)
    + r")\s*(?:\([^)]*\))?\s*(?:[:=|\u2013\u2014]|-\s)\s*(?P<value>.*)$",
    re.IGNORECASE,
)
# A heading such as "Deal 94".
DEAL = re.compile(
    r"^[\s>*-]*deal\s*(?:no\.?|number|#)?\s*(?P<value>\d[\w/-]*)\s*[:.\u2013\u2014-]?\s*$", re.IGNORECASE
)
# Labels that say which LC a quote is for.
IDENTITY = ("line", "deal", "contract", "bank", "amount", "qty", "supplier", "vessel")
# Those that open a new group.
OPENERS = ("line", "deal")
# The rates.
PART_KEYS = ("conf", "interim", "ra")


def row_of(line: str) -> tuple[str, str] | None:
    """Purpose:  Read one line of an email.
    Inputs:   line.
    Output:   (key, value), or None when it has no label.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # A heading.
    deal = DEAL.match(line)
    # A deal number.
    if deal:
        # Its number.
        return "deal", deal.group("value")
    # A labelled value.
    row = ROW.match(line)
    # Its key and text.
    return (
        (next(key for key, _words in LABELS if row.group(key)), row.group("value").strip()) if row else None
    )


def rows_of(text: str) -> list[tuple[str, str]]:
    """Purpose:  The labelled lines of a text.
    Inputs:   text.
    Output:   (key, value) in the order of the text.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Every line with a label.
    return list(filter(None, map(row_of, text.splitlines())))


def named_by(group: dict[str, str]) -> set[str]:
    """Purpose:  The labels of a group that say which LC it is for.
    Inputs:   group - value by key.
    Output:   keys with a value.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Filled ones.
    return {key for key in IDENTITY if group.get(key)}


def has_rate(group: dict[str, str]) -> bool:
    """Purpose:  Say whether a group already has a rate.
    Inputs:   group - value by key.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Any part.
    return any(map(group.get, PART_KEYS))


def opens_group(key: str, group: dict[str, str]) -> bool:
    """Purpose:  Say whether a label starts the values of the next LC.
    Inputs:   key - the label; group - values so far.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # A second value of the same kind.
    is_second = key in group
    # A heading below other values.
    is_heading = key in OPENERS and bool(group)
    # An LC that is named below rates that belong to no LC.
    is_named_later = all((key in IDENTITY, not named_by(group), has_rate(group)))
    # One of the three.
    return any((is_second, is_heading, is_named_later))


def groups_of(rows: list[tuple[str, str]]) -> list[dict[str, str]]:
    """Purpose:  Split labelled lines into one group for each LC.
    Inputs:   rows - (key, value).
    Output:   value by key for each group.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # The first group.
    groups: list[dict[str, str]] = [{}]
    # In order.
    for key, value in rows:
        # The next LC.
        if opens_group(key, groups[-1]):
            # A new group.
            groups.append({})
        # Into the last one.
        groups[-1][key] = value
    # Every group.
    return groups
