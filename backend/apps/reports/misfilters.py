"""Module: reports / MIS filters.
Checks the MIS filters (MisFilters) and tests one consolidated row against them. Filters can be used
together (S6-A01). The date range uses the date the TC email was received (Q-S6-F17-1). The vessel
filter is an exact name, whatever the case, spaces and a leading MT or MV. The trade filter is the
number or the form on screen, "T-12".
Scope: BRD S6-A01; defaults Q-S6-A01-1, Q-S6-F17-1
"""

import re
from datetime import date

from apps.core.errors import ValidationFailed
from apps.reports.facts import STAGES
from apps.reports.tranches import LC_STATUS
from apps.vessels.records import plain_name

# Longest filter value.
VALUE_MAX = 200
# A trade id as stored or as on screen: "12" or "T-12".
TRADE = re.compile(r"^(?:T-)?0*([1-9]\d{0,17})$", re.ASCII | re.IGNORECASE)


def has_text(needle: str, haystack) -> bool:
    """Purpose:  Case-blind "contains" test.
    Inputs:   needle - filter text; haystack - row text or None.
    Output:   True when the text contains the filter.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01
    """
    # Empty never matches.
    return needle.lower() in (haystack or "").lower()


def received_day(row: dict) -> str:
    """Purpose:  The TC received date of a row as YYYY-MM-DD, or "".
    Inputs:   row - consolidated row.
    Output:   the date text.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-F17-1
    """
    # First ten characters of the ISO time.
    return (row["dates"]["tcReceived"] or "")[:10]


# Filter key to test(row, value).
TESTS = {
    "trade": lambda row, value: row["tradeId"] == value,
    "supplier": lambda row, value: value in (row["_supplierId"], row["supplier"]),
    "commodity": lambda row, value: (
        value == row["_commodityId"] if value.isdigit() else has_text(value, row["commodity"])
    ),
    "bank": lambda row, value: row["bank"] == value,
    "vessel": lambda row, value: plain_name(value) in set(map(plain_name, row["_vessels"])) - {""},
    "stage": lambda row, value: row["stage"] == value,
    "status": lambda row, value: row["lcStatus"] == value,
    "from": lambda row, value: "" < received_day(row) >= value,
    "to": lambda row, value: "" < received_day(row) <= value,
}
# Fixed lists some filters must use.
ALLOWED = {"stage": set(STAGES.values()), "status": set(LC_STATUS.values())}


def check_date(key: str, value: str) -> None:
    """Purpose:  Check a date filter.
    Inputs:   key - "from" or "to"; value - filter text.
    Output:   none.
    Errors:   ValidationFailed for text that is not YYYY-MM-DD.
    Security: OWASP A03.
    Scope:    BRD S6-A01 (date range)
    """
    try:
        # ISO date only.
        date.fromisoformat(value)
    except ValueError as error:  # failure path
        # Plain message.
        raise ValidationFailed(code="MIS_FILTER", message=f"Enter the {key} date as YYYY-MM-DD.") from error


def trade_number(value: str) -> str:
    """Purpose:  The stored number of a trade filter.
    Inputs:   value - "12" or "T-12".
    Output:   the digits, "12".
    Errors:   ValidationFailed for any other text.
    Security: OWASP A03 - digits only.
    Scope:    default Q-S6-A07-1
    """
    # Number, with or without the screen's "T-".
    found = TRADE.match(value.strip())
    # Anything else.
    if found is None:
        # Plain message.
        raise ValidationFailed(code="MIS_FILTER", message="Enter the trade as its number, for example T-12.")
    # Digits.
    return found[1]


def clean_filters(raw) -> dict[str, str]:
    """Purpose:  Check the MIS filters.
    Inputs:   raw - filters from the query string or a body.
    Output:   {key: value} without empty values; the trade as its number.
    Errors:   ValidationFailed for an unknown key, a long value, a bad date, a bad trade or a value not
              in its list.
    Security: OWASP A03 - fixed keys, sizes and lists.
    Scope:    BRD S6-A01
    """
    # Text values only, empty ones dropped.
    filters = text_filters(raw)
    # Known keys and short values.
    check_keys(filters)
    # Dates.
    for key in {"from", "to"} & set(filters):
        # Each date.
        check_date(key, filters[key])
    # Listed values.
    check_lists(filters)
    # Checked filters, the trade as its number.
    return filters | ({"trade": trade_number(filters["trade"])} if "trade" in filters else {})


def text_filters(raw) -> dict[str, str]:
    """Purpose:  Filters as text, without empty values.
    Inputs:   raw - query parameters or a body object.
    Output:   {key: value}.
    Errors:   ValidationFailed when the filters are not an object.
    Security: OWASP A03 - type checked.
    Scope:    BRD S6-A01
    """
    # An object or nothing.
    if not isinstance(raw, dict | None):
        # Plain message.
        raise ValidationFailed(code="MIS_FILTER", message="Use only the filters on the screen.")
    # Non-empty values as text.
    return {str(key): str(value) for key, value in (raw or {}).items() if value not in (None, "")}


def check_keys(filters: dict[str, str], known=frozenset(TESTS)) -> None:
    """Purpose:  Refuse unknown filter keys and long values.
    Inputs:   filters - text filters; known - the keys the screen has, the MIS ones unless given.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 - fixed keys and sizes.
    Scope:    BRD S6-A01
    """
    # Known keys and short values.
    if not set(filters) <= set(known) or any(len(value) > VALUE_MAX for value in filters.values()):
        # Plain message.
        raise ValidationFailed(code="MIS_FILTER", message="Use only the filters on the screen.")


def check_lists(filters: dict[str, str]) -> None:
    """Purpose:  Refuse a stage or LC status that is not in its list.
    Inputs:   filters - text filters.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 - fixed lists.
    Scope:    BRD S6-A01
    """
    # Listed values.
    if any(filters[key] not in allowed for key, allowed in ALLOWED.items() if key in filters):
        # Plain message.
        raise ValidationFailed(code="MIS_FILTER", message="Choose the stage and status from the lists.")


def row_matches(row: dict, filters: dict[str, str]) -> bool:
    """Purpose:  Test one consolidated row against every filter.
    Inputs:   row - consolidated row; filters - checked filters.
    Output:   True when every filter matches.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01 (filters used together)
    """
    # All filters.
    return all(TESTS[key](row, value) for key, value in filters.items())
