"""Module: plan / which column of finance's Excel file holds which value.
Emami has not shared its plan format yet, so no format is built in. A user says once which column is which,
and every later version is read the same way.
Scope: decisions D31, D43; BRD S4-A02
"""

import json
from dataclasses import dataclass

from apps.core.errors import ValidationFailed
from apps.masters.models import AppSetting, setting
from apps.masters.workbook import plain
from apps.plan.book import Sheet
from apps.plan.titles import labels, neat, same_title, title_rows, titles_in

# Setting that keeps the choice as JSON: {"sheet", "among", "headerRow", "columns": {field: title}}.
SETTING = "plan_columns"
# Field key, name on the screen, needed.
FIELDS = (
    ("date", "LC date", True),
    ("bank", "LC bank", True),
    ("supplier", "Supplier", True),
    ("vessel", "Vessel", True),
    ("qty", "Quantity (MT)", True),
    ("payment", "Payment type", False),
    ("tenor", "Payment days", False),
    ("rate", "Rate per MT", False),
    ("value", "LC value", False),
    ("currency", "Currency", False),
    ("commodity", "Commodity", False),
    ("ref", "Line number", False),
)
# Name by key.
LABELS = {key: label for key, label, _needed in FIELDS}
# One column of each of these pairs is enough.
EITHER = (("payment", "tenor"), ("rate", "value"))
# Rows shown to the user.
SAMPLE_ROWS = 15


@dataclass(frozen=True)
class Table:
    """The plan inside a sheet."""

    # The sheet.
    sheet: Sheet
    # Row of the titles, counted from zero.
    head: int
    # Field key to column, counted from zero.
    places: dict[str, int]
    # Field key to column title.
    titles: dict[str, str]


def saved_columns() -> dict | None:
    """Purpose:  The column choice a user made.
    Inputs:   none.
    Output:   {"sheet", "among", "headerRow", "columns"}, or None before the first choice.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Stored text.
    try:
        # As JSON.
        return json.loads(setting(SETTING) or "null")
    except ValueError:  # failure path
        # Damaged: ask again.
        return None


def places_in(cells: list[str], wanted: dict[str, str]) -> dict[str, int] | None:
    """Purpose:  The column of every chosen title in one row.
    Inputs:   cells - titles of the row; wanted - title by field key.
    Output:   place by field key; None when one is missing.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Every title is here.
    if set(wanted.values()) <= set(cells):
        # Their places.
        return {key: cells.index(title) for key, title in wanted.items()}
    # Not this row.
    return None


def table_in(sheet: Sheet, titles: dict[str, str]) -> Table | None:
    """Purpose:  Find the row with every chosen title.
    Inputs:   sheet; titles - title by field key.
    Output:   the table, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Titles as compared.
    wanted = {key: same_title(title) for key, title in titles.items()}
    # Only the first rows.
    for index in title_rows(sheet):
        # Columns in this row.
        places = places_in(list(map(str.lower, labels(sheet, index))), wanted)
        # Every title is here.
        if places is not None:
            # Row and places.
            return Table(sheet, index, places, titles)
    # Not in this sheet.
    return None


def tables_in(book: dict[str, Sheet], titles: dict[str, str]) -> dict[str, Table]:
    """Purpose:  The sheets that have the plan columns.
    Inputs:   book - sheets; titles - title by field key.
    Output:   table by sheet name.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Each sheet.
    found = {name: table_in(sheet, titles) for name, sheet in book.items()}
    # With a table.
    return {name: table for name, table in found.items() if table}


def find_table(book: dict[str, Sheet], saved: dict) -> Table | None:
    """Purpose:  The plan in a file.
    Inputs:   book - sheets; saved - the column choice.
    Output:   the table; None when no sheet has the columns, or when several have them and the user never
              chose between these.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Sheets with the columns.
    tables = tables_in(book, saved["columns"])
    # Only one.
    if len(tables) == 1:
        # That one.
        return next(iter(tables.values()))
    # The user knew all of them when choosing.
    known = set(saved.get("among") or [saved["sheet"]])
    # The chosen sheet.
    return tables.get(saved["sheet"]) if tables.keys() <= known else None


def missing_titles(book: dict[str, Sheet], titles: dict[str, str]) -> list[str]:
    """Purpose:  The chosen titles that no sheet of a new file has.
    Inputs:   book - sheets; titles - title by field key.
    Output:   titles as chosen.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Every title in the file.
    seen = set().union(*map(titles_in, book.values()))
    # Not among them.
    return [title for title in titles.values() if same_title(title) not in seen]


def why_waiting(book: dict[str, Sheet], saved: dict | None) -> str:
    """Purpose:  Say why a file waits for a user.
    Inputs:   book - sheets; saved - the column choice or None.
    Output:   one sentence, or "" for the first file.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Never chosen yet.
    if not saved:
        # No reason needed.
        return ""
    # Several sheets fit.
    names = ", ".join(tables_in(book, saved["columns"]))
    # Choose one.
    if names:
        # Their names.
        return f"Several sheets have these columns: {names}. Choose the sheet to read."
    # Renamed columns.
    missing = ", ".join(missing_titles(book, saved["columns"]))
    # Their old names, or the columns are there but not in one table.
    return (
        f"These columns are not in the file: {missing}."
        if missing
        else "The columns are not in one row of one sheet."
    )


def has_none(pair: tuple[str, str], chosen: dict[str, str]) -> bool:
    """Purpose:  Say whether neither field of a pair is chosen.
    Inputs:   pair - two field keys; chosen - title by field key.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Nothing in common.
    return not chosen.keys() & set(pair)


def gaps_of(chosen: dict[str, str]) -> list[str]:
    """Purpose:  The columns a choice still needs.
    Inputs:   chosen - title by field key.
    Output:   names of the missing fields.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Needed ones that are not chosen.
    gaps = [label for key, label, is_needed in FIELDS if is_needed > (key in chosen)]
    # One of each pair.
    return gaps + [f"{LABELS[one]} or {LABELS[two]}" for one, two in EITHER if has_none((one, two), chosen)]


def check_choice(columns) -> dict[str, str]:
    """Purpose:  Check the columns a user chose.
    Inputs:   columns - title by field key, as sent.
    Output:   the known fields with a title.
    Errors:   ValidationFailed when a needed column is missing.
    Security: OWASP A03 - only known field keys are kept.
    Scope:    decisions D31, D43
    """
    # An object only.
    sent = columns if isinstance(columns, dict) else {}
    # Known fields with a title.
    chosen = {key: neat(sent[key])[:200] for key in LABELS if sent.get(key)}
    # What is still missing.
    gaps = gaps_of(chosen)
    # Not complete.
    if gaps:
        # Their names.
        raise ValidationFailed(code="PLAN_COLUMNS", message=f"Choose a column for: {', '.join(gaps)}.")
    # Complete.
    return chosen


def check_sheet(book: dict[str, Sheet], name: str, chosen: dict[str, str]) -> None:
    """Purpose:  Check that the chosen sheet has the chosen titles in one row.
    Inputs:   book - sheets; name - the chosen sheet; chosen - title by field key.
    Output:   none.
    Errors:   ValidationFailed, so that a wrong choice is never kept.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The sheet only.
    picked = {title: sheet for title, sheet in book.items() if title == name}
    # Its table.
    if tables_in(picked, chosen):
        # Fine.
        return
    # What is not there.
    missing = ", ".join(missing_titles(picked, chosen))
    # Plain words.
    detail = f"These titles are not in it: {missing}." if missing else "Choose titles of one row."
    # Refused.
    raise ValidationFailed(code="PLAN_TITLES", message=f'The sheet "{name}" cannot be read. {detail}')


def save_columns(sheet: str, header_row, columns: dict[str, str], among: list[str] | None = None) -> None:
    """Purpose:  Keep the column choice for every later version.
    Inputs:   sheet - sheet name; header_row - row number for the screen; columns - title by field key;
              among - all sheets that had these columns.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # One JSON text.
    text = json.dumps(
        {"sheet": sheet, "among": among or [sheet], "headerRow": header_row, "columns": columns}
    )
    # Create or replace.
    AppSetting.objects.update_or_create(
        key=SETTING,
        defaults={"value": text, "description": "Columns of the LC plan Excel file, as chosen on screen."},
    )


def samples(book: dict[str, Sheet]) -> list[dict]:
    """Purpose:  The first rows of each sheet, for the user who chooses the columns.
    Inputs:   book - sheets.
    Output:   [{"name", "rows", "titles"}] with text cells; titles are the texts mapColumns takes.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Each sheet.
    return [
        {
            "name": name,
            "rows": [[plain(cell)[:80] for cell in row] for row in sheet.rows[:SAMPLE_ROWS]],
            "titles": [labels(sheet, index) for index in title_rows(sheet)[:SAMPLE_ROWS]],
        }
        for name, sheet in book.items()
    ]
