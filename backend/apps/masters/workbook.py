"""Module: masters / master workbook reader.
Reads the master sheets (M1 to M8) of the Excel the client fills: titles in row 4, records from row 5.
Columns are found by how their title starts, so their order may change. A title with * must be filled.
It only reads; workbook_load.py checks and saves.
Scope: D27 (all data comes from masters)
"""

from dataclasses import dataclass
from datetime import date

from apps.core.errors import ValidationFailed

# Row of the column titles; records start below it.
TITLE_ROW = 4
# Most records read from one sheet.
ROWS_MAX = 2000


@dataclass(frozen=True)
class Record:
    """One filled row of a master sheet."""

    # Sheet title.
    sheet: str
    # Row number in Excel.
    row: int
    # Values by key.
    data: dict


def plain(value) -> str:
    """Purpose:  A cell as trimmed text.
    Inputs:   value - cell value.
    Output:   the text; whole numbers without ".0"; "" for an empty cell.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Excel keeps every number as a decimal.
    if isinstance(value, float) and value.is_integer():
        # Whole number.
        value = int(value)
    # Text.
    return "" if value is None else str(value).strip()


def flag(value) -> bool:
    """Purpose:  A Yes or No cell; empty means yes.
    Inputs:   value - cell value.
    Output:   True or False.
    Errors:   ValidationFailed for any other text.
    Security: OWASP A03 - fixed values only.
    Scope:    D27
    """
    # Lower-case text.
    answer = plain(value).lower() or "yes"
    # Yes or no only.
    if answer not in ("yes", "no"):
        # Plain message.
        raise ValidationFailed(code="EXCEL_VALUE", message=f'Write Yes or No, not "{plain(value)}".')
    # Answer.
    return answer == "yes"


def flag_or_empty(value) -> bool | None:
    """Purpose:  A Yes or No cell where empty means "not known".
    Inputs:   value - cell value.
    Output:   True, False, or None for an empty cell.
    Errors:   ValidationFailed for any other text.
    Security: a fact nobody stated is never filled in as a yes.
    Scope:    D27, D29
    """
    # Empty stays empty.
    return flag(value) if plain(value) else None


def amount(value):
    """Purpose:  A number cell.
    Inputs:   value - cell value; text such as "1,200" also counts.
    Output:   int or float, or None for an empty cell.
    Errors:   ValidationFailed for text that is not a number.
    Security: OWASP A03 - type checked; the range is checked when it is saved.
    Scope:    D27
    """
    # Text without thousands commas.
    text = plain(value).replace(",", "")
    try:
        # Number, or None.
        return None if not text else int(text) if text.isdigit() else float(text)
    except ValueError as error:  # failure path
        # Plain message.
        raise ValidationFailed(
            code="EXCEL_VALUE", message=f'Write a number, not "{plain(value)}".'
        ) from error


def day_text(value) -> str:
    """Purpose:  A date cell as ISO text.
    Inputs:   value - an Excel date or text.
    Output:   "YYYY-MM-DD", or the text as written (checked when it is saved).
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Excel dates are date objects.
    return value.isoformat()[:10] if isinstance(value, date) else plain(value)


def lines(value) -> list[str]:
    """Purpose:  A cell with one entry per line.
    Inputs:   value - cell value.
    Output:   the filled lines.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Filled lines only.
    return [line.strip() for line in plain(value).splitlines() if line.strip()]


def names(value) -> list[str]:
    """Purpose:  A cell with entries separated by commas.
    Inputs:   value - cell value.
    Output:   the filled entries.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Filled entries only.
    return [item.strip() for item in plain(value).split(",") if item.strip()]


def place_of(titles: list[str], start: str) -> int:
    """Purpose:  The position of the first title that starts with a text.
    Inputs:   titles - the titles of the sheet; start - how the title starts.
    Output:   the position.
    Errors:   ValidationFailed when no title starts that way.
    Security: none.
    Scope:    D27
    """
    # Every title that fits.
    found = [place for place, title in enumerate(titles) if title.lower().startswith(start.lower())]
    # None.
    if not found:
        # Plain message.
        raise ValidationFailed(code="EXCEL_COLUMN", message=f'There is no column "{start}" in row 4.')
    # First.
    return found[0]


def title_places(sheet, columns: tuple) -> dict[str, tuple[int, bool]]:
    """Purpose:  Find each column of a sheet by how its title starts.
    Inputs:   sheet - openpyxl sheet; columns - (title start, key, reader) entries.
    Output:   {key: (position, must be filled)}.
    Errors:   ValidationFailed when a column is missing.
    Security: none.
    Scope:    D27
    """
    # Titles as text.
    titles = [plain(cell.value) for cell in sheet[TITLE_ROW]]
    # Places found so far.
    places = {}
    # Column by column.
    for start, key, _read in columns:
        # Where it stands.
        position = place_of(titles, start)
        # Position, and needed when the title has a star.
        places[key] = (position, "*" in titles[position])
    # Places.
    return places


def read_row(cells: tuple, columns: tuple, places: dict) -> dict:
    """Purpose:  The values of one row by key.
    Inputs:   cells - cell values; columns - (title start, key, reader); places - from title_places.
    Output:   {key: value}.
    Errors:   ValidationFailed naming the column, for an empty needed cell or a wrong value.
    Security: OWASP A03 - each cell goes through its reader.
    Scope:    D27
    """
    # Values by key.
    data = {}
    # Column by column.
    for start, key, read in columns:
        # Cell and whether it must be filled.
        position, needed = places[key]
        # Empty but needed.
        if needed and not plain(cells[position]):
            # Plain message.
            raise ValidationFailed(code="EXCEL_EMPTY", message=f"{start}: fill this cell.")
        # Value.
        data[key] = read(cells[position])
    # Values.
    return data


def filled_rows(sheet) -> list[tuple[int, tuple]]:
    """Purpose:  The rows below the titles that have any value.
    Inputs:   sheet - openpyxl sheet.
    Output:   (row number, cell values) entries.
    Errors:   none.
    Security: OWASP A04 - at most 2000 rows are read.
    Scope:    D27
    """
    # Rows below the titles.
    rows = sheet.iter_rows(min_row=TITLE_ROW + 1, max_row=TITLE_ROW + ROWS_MAX, values_only=True)
    # Any filled cell.
    return [(number, cells) for number, cells in enumerate(rows, TITLE_ROW + 1) if any(map(plain, cells))]
