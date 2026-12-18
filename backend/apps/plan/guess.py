"""Module: plan / a first suggestion which column is which.
The names come from the LC details file Emami gave and from the screen. The user always confirms the choice.
Scope: decision D43
"""

from apps.plan.book import Sheet
from apps.plan.titles import labels, same_title, title_rows

# Field key to the titles that may stand for it, best first.
NAMES = {
    "date": ("lc date/ bc date", "lc date", "lc opening date"),
    "bank": ("lc issuing bank", "lc bank", "lc opening bank", "issuing bank", "bank"),
    "supplier": ("contracts / beneficiary", "supplier", "beneficiary", "supplier name"),
    "vessel": ("nomination / vessel information / vessel name", "vessel", "vessel name"),
    "qty": ("letter of credit / qty", "qty", "qty (mt)", "quantity (mt)", "quantity"),
    "payment": ("type of lc", "payment type", "payment", "payment terms"),
    "tenor": ("tenor of lc/port of discharge", "tenor of lc", "tenor", "usance days", "payment days"),
    "rate": ("letter of credit / rate", "rate", "rate usd", "rate per mt", "price"),
    "value": ("letter of credit / amount", "amount", "lc value", "value"),
    "currency": ("currency",),
    "commodity": ("product", "commodity"),
    "ref": ("lc line", "line number"),
}
# Columns a row must have before it is suggested.
FOUND_MIN = 4


def first_known(names: tuple[str, ...], known: dict[str, str]) -> str:
    """Purpose:  The title for one field.
    Inputs:   names - usual titles, best one first; known - titles of the row by their compared form.
    Output:   the title as written, or "".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The first usual one that is there.
    return next((known[name] for name in names if name in known), "")


def guessed(titles: list[str]) -> dict[str, str]:
    """Purpose:  Guess the columns of one title row.
    Inputs:   titles - of the row.
    Output:   title by field key, for the fields that were found.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The first one of each title wins.
    known = {same_title(title): title for title in filter(None, reversed(titles))}
    # Each field.
    found = {key: first_known(names, known) for key, names in NAMES.items()}
    # Found ones.
    return {key: title for key, title in found.items() if title}


def suggestion(book: dict[str, Sheet]) -> dict | None:
    """Purpose:  The column choice to show first.
    Inputs:   book - sheets.
    Output:   {"sheet", "headerRow", "columns"} of the best title row, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Every row where titles can be.
    tries = [
        {"sheet": name, "headerRow": index + 1, "columns": guessed(labels(sheet, index))}
        for name, sheet in book.items()
        for index in title_rows(sheet)
    ]
    # The one with the most columns; the first such row.
    best = max(tries, key=lambda item: len(item["columns"]), default=None)
    # Only when enough of them fit.
    return best if best and len(best["columns"]) >= FOUND_MIN else None
