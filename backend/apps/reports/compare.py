"""Module: reports / side-by-side comparison of suppliers and of banks.
The comparison a user picked on the MIS screen, one column per supplier or bank as on the screen, and
report R12 with both comparisons in one file. A supplier is picked by its master id, or by its name;
a name may hold a comma, so the pick is a list, and the older text with commas is read too.
Scope: BRD S6-A05, S6-F12; defaults Q-S6-A07-2, Q-S6-A06-1, Q-S6-M02-1
"""

from apps.core.errors import ValidationFailed
from apps.reports.mis import all_rows, sees_costs
from apps.reports.misfilters import clean_filters
from apps.reports.mistables import AVERAGE_COST, bank_names, yes_no
from apps.reports.stats import bank_stats, supplier_stats

# Most suppliers or banks in one pick, and the longest pick sent as text.
PICK_MAX, TEXT_MAX = 200, 20000
# First column of a comparison.
MEASURE = "Measure"
# Measure name and statistic key, by kind, in screen order.
LINES = {
    "suppliers": (
        ("In supplier master", "supplierInMaster"),
        ("LC count", "lcCount"),
        ("Total LC value (USD)", "totalUsd"),
        (AVERAGE_COST, "avgConfPct"),
        ("Discharged (MT)", "dischargedMt"),
        ("On time", "onTime"),
        ("Delayed", "delayed"),
    ),
    "banks": (("LC count", "lcCount"), ("LC value (USD)", "lcValueUsd"), (AVERAGE_COST, "avgConfPct")),
}


def as_dict(raw) -> dict:
    """Purpose:  The comparison filters as a plain dict, from JSON or from a form with a repeated pick.
    Inputs:   raw - the body sent.
    Output:   {key: value}; pick is a list when it was repeated.
    Errors:   ValidationFailed when the body is not an object.
    Security: OWASP A03 - type checked.
    Scope:    default Q-S6-A07-2
    """
    # An object only.
    if not isinstance(raw, dict):
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message="Choose what to compare.")
    # A form keeps every value of a repeated key.
    if hasattr(raw, "getlist"):
        # Single values, and the whole pick; one value stays text.
        return raw.dict() | {"pick": raw.getlist("pick") if len(raw.getlist("pick")) > 1 else raw.get("pick")}
    # JSON.
    return dict(raw)


def is_entry(value) -> bool:
    """Purpose:  Say whether one picked value is a plain id or name.
    Inputs:   value - one entry of the pick.
    Output:   True for a number or a text that is neither empty nor too long.
    Errors:   none.
    Security: OWASP A03 - type and size checked.
    Scope:    default Q-S6-A07-2
    """
    # Plain type and a sensible length.
    return isinstance(value, str | int) and 0 < len(str(value).strip()) <= TEXT_MAX


def clean_pick(value) -> list[str] | str:
    """Purpose:  Check the suppliers or banks picked.
    Inputs:   value - list of ids or names, or the older text "3,7" or "Name A,Name B".
    Output:   the list of texts, or the text unchanged.
    Errors:   ValidationFailed for nothing picked, a wrong type or too much text.
    Security: OWASP A03 - types and sizes checked; only compared with names, never put in a query.
    Scope:    default Q-S6-A07-2
    """
    # Older text is checked the same way, as one entry.
    entries = value if isinstance(value, list) else [value]
    # Nothing picked, too many, or not plain values.
    if not 0 < len(entries) <= PICK_MAX or not all(map(is_entry, entries)):
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message="Choose two or more to compare.")
    # A list names each one; text is read against the names later.
    return list(map(str, value)) if isinstance(value, list) else str(value)


def clean_compare(raw) -> dict:
    """Purpose:  Check the filters of the comparison export.
    Inputs:   raw - MIS filters plus "kind" ("suppliers" or "banks") and "pick".
    Output:   the checked MIS filters plus "kind" and "pick".
    Errors:   ValidationFailed.
    Security: OWASP A03 - fixed keys, lists and sizes.
    Scope:    BRD S6-A05; defaults Q-S6-A07-2, Q-P-M22-1
    """
    # The body.
    filters = as_dict(raw)
    # What is compared, and who is picked.
    kind, pick = filters.pop("kind", None) or "suppliers", filters.pop("pick", None)
    # Two kinds only.
    if kind not in ("suppliers", "banks"):
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message="Compare suppliers or banks.")
    # The rest are the MIS filters.
    return clean_filters(filters) | {"kind": kind, "pick": clean_pick(pick)}


def subjects(kind: str, filters: dict, user) -> list[dict]:
    """Purpose:  The statistics of every supplier or bank, with the ids it can be picked by.
    Inputs:   kind - "suppliers" or "banks"; filters - checked MIS filters; user - who asks.
    Output:   the statistics, each with "name" and "keys".
    Errors:   none.
    Security: Q-S6-A06-1 - the average cost is None without the financing view right.
    Scope:    BRD S6-A05
    """
    # Rows and the cost right.
    rows, costs = all_rows(filters), sees_costs(user)
    # Suppliers: by master id, and by name.
    if kind == "suppliers":
        # Every supplier in the rows.
        return [
            stat | {"name": stat["supplier"], "keys": {stat["supplierId"], stat["supplier"]} - {None}}
            for stat in supplier_stats(rows, costs)
        ]
    # Banks: by id.
    names = bank_names()
    # Every bank of the master.
    return [stat | {"name": names[stat["bank"]], "keys": {stat["bank"]}} for stat in bank_stats(rows, costs)]


def named_in(text: str, names: set[str]) -> set[str]:
    """Purpose:  The ids or names that stand between the commas of a text.
    Inputs:   text - for example "3,7" or "Name A,Name B, Inc"; names - every id and name there is.
    Output:   those found; a name that holds a comma itself stays whole.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A07-2
    """
    # What is left to read, and what was found.
    left, found = f",{text},", set()
    # The longest first, so a name is never taken for a part of another one.
    for name in sorted(names, key=len, reverse=True):
        # A whole entry.
        if f",{name}," in left:
            # Found.
            found.add(name)
            # Taken out of the text.
            left = left.replace(f",{name},", ",,")
    # Names found.
    return found


def picked(found: list[dict], pick: list[str] | str) -> list[dict]:
    """Purpose:  The suppliers or banks a user picked.
    Inputs:   found - subjects; pick - list of ids or names, or text with commas.
    Output:   the picked ones, in the order of the screen.
    Errors:   none; a pick the filters leave out is skipped.
    Security: none.
    Scope:    default Q-S6-A07-2 (a name may hold a comma)
    """
    # Every id and name.
    names = set().union(*(item["keys"] for item in found))
    # A list names each one exactly.
    chosen = set(pick) if isinstance(pick, list) else named_in(pick, names)
    # By any of its keys.
    return [item for item in found if item["keys"] & chosen]


def measures_of(kind: str, costs: bool) -> list[tuple[str, str]]:
    """Purpose:  The measures of a comparison this user may see.
    Inputs:   kind - "suppliers" or "banks"; costs - may see costs.
    Output:   (title, statistic key) pairs in screen order.
    Errors:   none.
    Security: Q-S6-A06-1 - the cost line is left out without the financing view right, as on screen.
    Scope:    BRD S6-A05
    """
    # Every measure, or all but the cost.
    return [line for line in LINES[kind] if costs or line[1] != "avgConfPct"]


def lines_of(kind: str, found: list[dict], costs: bool) -> list[list]:
    """Purpose:  The measures of the comparison, one line each, one cell per supplier or bank.
    Inputs:   kind - "suppliers" or "banks"; found - the ones compared; costs - may see costs.
    Output:   rows of [measure, value, value, ...].
    Errors:   none.
    Security: see measures_of.
    Scope:    BRD S6-A05
    """
    # One line per measure; a flag reads Yes or No.
    return [[title, *(yes_no(item[key]) for item in found)] for title, key in measures_of(kind, costs)]


def compare_table(filters: dict, user) -> tuple:
    """Purpose:  The picked suppliers or banks side by side, one column each (export "mis-compare").
    Inputs:   filters - from clean_compare; user - who asks.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: costs follow the same rule as the MIS (financing viewers only).
    Scope:    BRD S6-A05, S6-F12
    """
    # MIS filters without the two keys of the comparison.
    kind, mis = filters["kind"], {key: value for key, value in filters.items() if key not in ("kind", "pick")}
    # The picked ones.
    found = picked(subjects(kind, mis, user), filters["pick"])
    # Table.
    return f"Compare {kind}", [MEASURE, *names_of(found)], lines_of(kind, found, sees_costs(user))


def names_of(found: list[dict]) -> list[str]:
    """Purpose:  The column titles of the suppliers or banks compared.
    Inputs:   found - subjects.
    Output:   their names.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A05
    """
    # One column each; an empty name is said in words.
    return [item["name"] or "Supplier not found" for item in found]


def r12_compare(filters: dict, user) -> tuple:
    """Purpose:  R12: every supplier side by side, then every bank side by side, in one file.
    Inputs:   filters - checked MIS filters; user - who asks (None for a schedule).
    Output:   (title, columns, rows); the banks start after an empty row with their own heading.
    Errors:   none.
    Security: Q-S6-A06-1 - no cost line without the financing view right.
    Scope:    BRD S6-A05, S6-A07; defaults Q-S6-A07-2, Q-P-M22-1
    """
    # Both groups.
    suppliers, banks = subjects("suppliers", filters, user), subjects("banks", filters, user)
    # Cost right.
    costs = sees_costs(user)
    # Suppliers, an empty row, then the banks under their own heading.
    rows = [
        *lines_of("suppliers", suppliers, costs),
        [],
        ["Measure, by bank", *names_of(banks)],
        *lines_of("banks", banks, costs),
    ]
    # Report.
    return "Suppliers and banks compared", ["Measure, by supplier", *names_of(suppliers)], rows
