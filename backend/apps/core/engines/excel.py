"""Module: core / Excel export engine.
Turns a table (column titles and rows) into an .xlsx file. Every MIS view and report uses it.
Scope: SOW step 6 automation line 6 (Excel export of any view), S6-M03 (Excel format)
"""

import io
from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

# Characters that make a spreadsheet treat a cell as a formula.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
# Values that keep their type in a cell.
TYPED = (int, float, date, datetime)


def safe_cell(value):
    """Purpose:  Make one value safe and plain for a spreadsheet cell.
    Inputs:   value - any value from the database.
    Output:   a number, date (local time, no zone) or text; text that could start a formula gets a
              leading quote.
    Errors:   none.
    Security: OWASP A03 - formula injection: text from emails never runs as a formula.
    Scope:    SOW step 6 automation line 6
    """
    # Decimals become floats for Excel.
    if isinstance(value, Decimal):
        # Typed number.
        return float(value)
    # Numbers and dates stay typed; booleans and the rest become text.
    if isinstance(value, TYPED) and not isinstance(value, bool):
        # Typed value, times in local time.
        return local_time(value)
    # Text, with formula starters neutralised.
    return safe_text("" if value is None else str(value))


def local_time(value):
    """Purpose:  A zone-aware time as local time without the zone; any other value unchanged.
    Inputs:   value - a typed cell value.
    Output:   the value Excel can store (Excel keeps no time zone).
    Errors:   none.
    Security: none.
    Scope:    S6-M03 (Excel format)
    """
    # Zone-aware times only.
    if isinstance(value, datetime) and value.tzinfo:
        # Local, without the zone.
        return timezone.localtime(value).replace(tzinfo=None)
    # Unchanged.
    return value


def safe_text(text: str) -> str:
    """Purpose:  Stop a text cell from being read as a formula.
    Inputs:   text - the cell text.
    Output:   the text, with a leading quote when it starts like a formula.
    Errors:   none.
    Security: OWASP A03 - formula injection.
    Scope:    SOW step 6 automation line 6
    """
    # Neutralise formula starters.
    return "'" + text if text.startswith(FORMULA_START) else text


def to_xlsx(title: str, columns: list[str], rows: list[list]) -> bytes:
    """Purpose:  Build one sheet with a bold header row and the given rows.
    Inputs:   title - sheet title; columns - column titles; rows - lists of values.
    Output:   the .xlsx bytes.
    Errors:   none.
    Security: every cell passes through safe_cell.
    Scope:    SOW step 6 automation line 6
    """
    # New workbook with one sheet.
    book = Workbook()
    # The sheet, titled (Excel allows 31 characters).
    sheet = book.active
    # Title.
    sheet.title = title[:31]
    # Header row.
    sheet.append(columns)
    # Data rows.
    for row in rows:
        # Safe values only.
        sheet.append([safe_cell(value) for value in row])
    # Bold header and readable widths.
    for index, _name in enumerate(columns, 1):
        # Header cell bold.
        sheet.cell(row=1, column=index).font = Font(bold=True)
        # Fixed readable width.
        sheet.column_dimensions[get_column_letter(index)].width = 20
    # Bytes.
    out = io.BytesIO()
    # Save.
    book.save(out)
    # Done.
    return out.getvalue()
