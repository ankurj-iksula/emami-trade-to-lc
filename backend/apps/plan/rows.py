"""Module: plan / reading the rows below the column titles.
Tells an LC line from an empty row, a total or a loose note, and reads its cells.
Scope: decisions D31, D43; BRD S4-A02
"""

import re
from decimal import Decimal

from apps.masters.workbook import plain
from apps.plan import cells as c
from apps.plan.cells import Cell
from apps.plan.columns import Table
from apps.trades.currency import currency_in

# The currency when none is written; LCs are opened in it.
USUAL = "USD"
# A total row.
TOTAL = re.compile(r"\s*(?:grand\s+|sub[\s-]*)?totals?\b", re.IGNORECASE)
# A merged cell of one of these counts once, not for each row.
ADDED = {"qty", "value"}
# How many values of a row must follow their columns.
TELLING_MIN = 2
# Part of the value by which quantity x rate may differ from it, the rounding of a value, and a cent.
VALUE_GAP, ROUNDING, CENT = Decimal("0.01"), Decimal(1), Decimal("0.01")


def raw_row(table: Table, index: int) -> dict:
    """Purpose:  The cells of one row by field key.
    Inputs:   table; index - the row.
    Output:   cell by key; the copy of a merged quantity or value is None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The row.
    row, copies = table.sheet.rows[index], table.sheet.copies
    # Each chosen column.
    return {
        key: None if key in ADDED and (index, place) in copies else row[place]
        for key, place in table.places.items()
    }


def is_name(raw) -> bool:
    """Purpose:  Say whether a cell can be a name.
    Inputs:   raw - the cell.
    Output:   True for a text with letters that is not a date or a number.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # A date or number cell is no name.
    return isinstance(raw, str) and any(char.isalpha() for char in raw)


def is_line(raw: dict) -> bool:
    """Purpose:  Tell an LC line from a note.
    Inputs:   raw - cell by key.
    Output:   True when a bank or supplier is named and at least two values follow their columns.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Names.
    named = {key for key in ("bank", "supplier", "vessel") if is_name(raw.get(key))}
    # Date and quantity that can be read.
    read = [c.day_cell(raw.get("date")).value, c.number_cell(raw.get("qty"), c.QTY_STEP).value]
    # Together.
    return bool({"bank", "supplier"} & named) and len([*named, *filter(None, read)]) >= TELLING_MIN


def is_total(cells: list) -> bool:
    """Purpose:  Say whether a row is a total.
    Inputs:   cells - all cells of the row.
    Output:   True when one starts with the word total.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Any text cell.
    return any(isinstance(cell, str) and TOTAL.match(cell) for cell in cells)


def worked_rate(value: Cell, qty: Cell) -> Cell:
    """Purpose:  Work the rate out from the LC value.
    Inputs:   value; qty - both read.
    Output:   the rate; two decimals when these give the value again, so that a rounded value makes no odd
              rate.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Value and quantity.
    total, amount = Decimal(value.value), Decimal(qty.value)
    # Four decimals.
    exact = (total / amount).quantize(c.RATE_STEP)
    # As a price is written.
    neat = exact.quantize(CENT)
    # The neat one when it fits.
    rate = c.short(neat if abs(neat * amount - total) <= ROUNDING else exact)
    # As sure as what it came from.
    return Cell(rate, rate, min(value.confidence, qty.confidence))


def rate_of_row(rate: Cell, value: Cell, qty: Cell) -> Cell:
    """Purpose:  The rate of a row, checked with the LC value.
    Inputs:   rate; value; qty - cells.
    Output:   the rate; worked out when the file has only the value, and only likely when quantity x rate is
              not the value.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # No value to check with.
    if value.value is None or qty.value is None:
        # As written.
        return rate
    # From the value.
    worked = worked_rate(value, qty)
    # No rate in the file.
    if rate.value is None:
        # Worked out.
        return worked
    # Difference.
    gap = abs(Decimal(worked.value) - Decimal(rate.value))
    # Close enough, or a question.
    return rate if gap <= Decimal(worked.value) * VALUE_GAP else Cell(rate.value, rate.text, c.LIKELY)


def currency_cell(raw: dict, titles: dict[str, str]) -> Cell:
    """Purpose:  The currency of a row.
    Inputs:   raw - cell by key; titles - title by key.
    Output:   the code; another one than USD is only likely, because LCs are opened in USD.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Where a currency can stand; the value counts only when the rate comes from it.
    keys = ["currency", "rate"] + ([] if plain(raw.get("rate")) else ["value"])
    # Cells first, then titles.
    texts = [plain(raw.get(key)) for key in keys] + [titles.get(key, "") for key in keys]
    # First one named.
    code = next(filter(None, map(currency_in, texts)), USUAL)
    # Asked when unusual.
    return Cell(code, code, c.SURE if code == USUAL else c.LIKELY)


def numbers_of(raw: dict, titles: dict[str, str]) -> dict[str, Cell]:
    """Purpose:  Quantity and rate of a row.
    Inputs:   raw - cell by key; titles - title by key, which can name a unit.
    Output:   {"qty", "rate"}.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Each number with the unit of its title.
    qty, value, rate = (
        c.number_cell(raw.get(key), step, titles.get(key, ""))
        for key, step in (("qty", c.QTY_STEP), ("value", c.RATE_STEP), ("rate", c.RATE_STEP))
    )
    # The rate checked with the value.
    return {"qty": qty, "rate": rate_of_row(rate, value, qty)}


def read_cells(raw: dict, titles: dict[str, str]) -> dict[str, Cell]:
    """Purpose:  Read all values of an LC line.
    Inputs:   raw - cell by key; titles - title by key.
    Output:   value by field key.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Each value.
    return numbers_of(raw, titles) | {
        "date": c.day_cell(raw.get("date")),
        "bank": c.bank_cell(raw.get("bank")),
        "supplier": c.supplier_cell(raw.get("supplier")),
        "vessel": c.text_cell(raw.get("vessel")),
        "currency": currency_cell(raw, titles),
        "payment": c.payment_cell(raw.get("payment"), raw.get("tenor")),
        "commodity": c.commodity_cell(raw.get("commodity")),
        "ref": c.text_cell(raw.get("ref")),
    }


def rows_below(table: Table) -> list[int]:
    """Purpose:  The rows of a plan below its titles.
    Inputs:   table.
    Output:   places of the rows, without totals.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Every row.
    places = range(table.head + 1, len(table.sheet.rows))
    # No total.
    return [at for at in places if not is_total(table.sheet.rows[at])]


def read_table(table: Table) -> tuple[list[dict[str, Cell]], list[int]]:
    """Purpose:  Read every row of the plan.
    Inputs:   table.
    Output:   (cells of each LC line, numbers of the filled rows that are no LC line).
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Found lines and other rows.
    lines, skipped = [], []
    # Each row below the titles.
    for index in rows_below(table):
        # Its cells.
        raw = raw_row(table, index)
        # An LC line.
        if is_line(raw):
            # Read.
            lines.append(read_cells(raw, table.titles))
        # A note, not an empty row.
        elif any(map(plain, raw.values())):
            # As Excel counts.
            skipped.append(index + 1)
    # Both.
    return lines, skipped
