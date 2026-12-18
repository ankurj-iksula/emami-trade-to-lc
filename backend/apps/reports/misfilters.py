"""Module: reports / MIS filters.
Checks the MIS filters (MisFilters) and tests one consolidated row against them. Filters can be used
together (S6-A01). The date range uses the date the TC email was received (Q-S6-F17-1).
Scope: BRD S6-A01; defaults Q-S6-A01-1, Q-S6-F17-1
"""

from datetime import date

from apps.core.errors import ValidationFailed
from apps.reports.facts import STAGES
from apps.reports.tranches import LC_STATUS

# Longest filter value.
VALUE_MAX = 100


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
    "vessel": lambda row, value: has_text(value, row["vessel"]),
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


def clean_filters(raw) -> dict[str, str]:
    """Purpose:  Check the MIS filters.
    Inputs:   raw - filters from the query string or a body.
    Output:   {key: value} without empty values.
    Errors:   ValidationFailed for an unknown key, a long value, a bad date or a value not in its list.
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
    # Checked filters.
    return filters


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


def check_keys(filters: dict[str, str]) -> None:
    """Purpose:  Refuse unknown filter keys and long values.
    Inputs:   filters - text filters.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 - fixed keys and sizes.
    Scope:    BRD S6-A01
    """
    # Known keys and short values.
    if not set(filters) <= set(TESTS) or any(len(value) > VALUE_MAX for value in filters.values()):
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
