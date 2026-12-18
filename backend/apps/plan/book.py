"""Module: plan / opening an Excel file of finance.
Reads .xlsx and the old .xls into plain rows. Hidden sheets are left out, and a merged cell gives its value to
every cell it covers.
Scope: decisions D31, D43
"""

from dataclasses import dataclass, field
from io import BytesIO
from zipfile import ZipFile

import xlrd
from openpyxl import load_workbook

from apps.core.errors import ValidationFailed

# First bytes of an old .xls file.
OLD_EXCEL = b"\xd0\xcf\x11\xe0"
# Most rows and columns read, and most bytes a packed file may unpack to.
ROWS_MAX, COLUMNS_MAX, UNPACKED_MAX = 530, 120, 100_000_000


@dataclass(frozen=True)
class Sheet:
    """The cells of one visible sheet."""

    # Rows of cell values.
    rows: list[list]
    # Cells filled from a merged cell: (row, column) to the (row, column) the value stands in.
    copies: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)


def covered(rows: list[list], area: tuple[int, int, int, int]) -> list[tuple[int, int]]:
    """Purpose:  The cells a merged cell covers, without its first one.
    Inputs:   rows - cell values; area - first row, row after, first column, column after.
    Output:   (row, column) of each cell inside the rows read.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The four sides.
    top, below, left, right = area
    # All cells in reading order.
    places = [
        (row, column)
        for row in range(top, min(below, len(rows)))
        for column in range(left, min(right, len(rows[row])))
    ]
    # Without the first.
    return places[1:]


def filled(rows: list[list], merged: list[tuple[int, int, int, int]]) -> Sheet:
    """Purpose:  Give the value of every merged cell to all cells it covers.
    Inputs:   rows - cell values; merged - (first row, row after, first column, column after) of each.
    Output:   the sheet.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Where each copied value comes from.
    copies = {}
    # Each merged cell.
    for area in merged:
        # Each cell it covers.
        for row, column in covered(rows, area):
            # The value of its first cell.
            rows[row][column] = rows[area[0]][area[2]]
            # Remembered.
            copies[(row, column)] = (area[0], area[2])
    # Done.
    return Sheet(rows, copies)


def new_sheet(sheet) -> Sheet:
    """Purpose:  The rows of one .xlsx sheet.
    Inputs:   sheet - an openpyxl sheet.
    Output:   the sheet.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Not more than the limits.
    last = min(sheet.max_row or 1, ROWS_MAX)
    # Values only.
    rows = [list(row) for row in sheet.iter_rows(max_row=last, max_col=COLUMNS_MAX, values_only=True)]
    # Merged cells, counted from zero.
    merged = [
        (area.min_row - 1, area.max_row, area.min_col - 1, area.max_col) for area in sheet.merged_cells.ranges
    ]
    # Filled.
    return filled(rows, merged)


def new_excel(content: bytes) -> dict[str, Sheet]:
    """Purpose:  The visible sheets of an .xlsx file.
    Inputs:   content - the file.
    Output:   sheet by name.
    Errors:   ValueError for a file that unpacks too large; any error of openpyxl.
    Security: OWASP A04 - the unpacked size is checked before the file is opened; formulas are never run and
              links never followed.
    Scope:    decisions D31, D43
    """
    # Size after unpacking.
    with ZipFile(BytesIO(content)) as packed:
        # All parts together.
        size = sum(part.file_size for part in packed.infolist())
    # Too large.
    if size > UNPACKED_MAX:
        # Stop.
        raise ValueError("the file unpacks to too many bytes")
    # Stored results in place of formulas.
    book = load_workbook(BytesIO(content), data_only=True, keep_links=False)
    # Visible ones.
    return {sheet.title: new_sheet(sheet) for sheet in book.worksheets if sheet.sheet_state == "visible"}


def old_value(cell, date_mode: int):
    """Purpose:  One cell of an .xls file as Python value.
    Inputs:   cell - an xlrd cell; date_mode - how the file counts days.
    Output:   date, number, text or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # A date.
    if cell.ctype == xlrd.XL_CELL_DATE:
        # With its time.
        return xlrd.xldate_as_datetime(cell.value, date_mode)
    # A number; .xls keeps whole numbers as fractions.
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        # Whole again.
        return int(cell.value) if cell.value.is_integer() else cell.value
    # Text, or nothing for an empty or wrong cell.
    return cell.value if cell.ctype == xlrd.XL_CELL_TEXT else None


def old_sheet(sheet, date_mode: int) -> Sheet:
    """Purpose:  The rows of one .xls sheet.
    Inputs:   sheet - an xlrd sheet; date_mode - how the file counts days.
    Output:   the sheet.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Values inside the limits.
    rows = [
        [old_value(cell, date_mode) for cell in sheet.row_slice(index, 0, COLUMNS_MAX)]
        for index in range(min(sheet.nrows, ROWS_MAX))
    ]
    # Its merged cells count from zero.
    return filled(rows, list(sheet.merged_cells))


def old_excel(content: bytes) -> dict[str, Sheet]:
    """Purpose:  The visible sheets of an .xls file.
    Inputs:   content - the file.
    Output:   sheet by name.
    Errors:   any error of xlrd.
    Security: OWASP A03 - values only; macros are never run.
    Scope:    decisions D31, D43
    """
    # Layout is needed for the merged cells.
    book = xlrd.open_workbook(file_contents=content, formatting_info=True)
    # Visible ones with rows.
    return {
        sheet.name: old_sheet(sheet, book.datemode)
        for sheet in book.sheets()
        if sheet.visibility == 0 and sheet.nrows
    }


def open_book(content: bytes) -> dict[str, Sheet]:
    """Purpose:  Read the cells of an Excel file.
    Inputs:   content - the file.
    Output:   visible sheet by name, in the order of the file.
    Errors:   ValidationFailed when the file cannot be opened.
    Security: OWASP A04 - a damaged or far too large file is refused with a plain message.
    Scope:    decisions D31, D43
    """
    # By its first bytes, not by its name.
    read = old_excel if content.startswith(OLD_EXCEL) else new_excel
    # Any damage in the file.
    try:
        # The sheets.
        return read(content)
    except Exception as error:  # noqa: BLE001 - both readers raise many types for a damaged file
        # One clear message.
        raise ValidationFailed(
            code="PLAN_FILE", message="The plan could not be opened. Save it as an .xlsx file."
        ) from error
