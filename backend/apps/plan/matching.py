"""Module: plan / which row of a new version is which LC line.
The file may have no line number, so a row is paired with the line it has the most values in common with.
Scope: decision D31
"""

from apps.plan.cells import Cell
from apps.plan.models import LCLine

# How much an equal value says that two lines are the same one.
WEIGHTS = {
    "bank": 3,
    "supplier": 3,
    "vessel": 3,
    "date": 2,
    "qty": 2,
    "rate": 1,
    "payment": 1,
    "commodity": 1,
}
# Points a pair needs, and how many of the names must agree.
POINTS_MIN, NAMES, NAMES_MIN = 7, {"bank", "supplier", "vessel"}, 2
# Points of the same line number: above any other score.
SAME_NUMBER = 100


def norm(text) -> str:
    """Purpose:  A text in the form versions are compared in.
    Inputs:   text - a cell text.
    Output:   small letters, single spaces.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Case and spaces say nothing.
    return " ".join(str(text or "").lower().split())


def same_keys(cells: dict[str, Cell], line: LCLine) -> set[str]:
    """Purpose:  The columns in which a row says what the last plan said for a line.
    Inputs:   cells - the row; line - the line.
    Output:   the keys with the same filled text.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Texts of the row.
    texts = {key: norm(cells[key].text) for key in WEIGHTS.keys() & cells.keys()}
    # Empty cells prove nothing.
    return {key for key, text in texts.items() if text and text == norm(line.plan_values.get(key))}


def same_number(cells: dict[str, Cell], line: LCLine) -> bool:
    """Purpose:  Say whether a row and a line have the same line number.
    Inputs:   cells - the row; line.
    Output:   True only for a written number.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Both as compared.
    number, known = norm(getattr(cells.get("ref"), "text", "")), norm(line.reference)
    # Written and the same.
    return bool(number) and number == known


def points(cells: dict[str, Cell], line: LCLine) -> int:
    """Purpose:  Score how well a row fits a line.
    Inputs:   cells - the row; line.
    Output:   points; 0 when it does not fit. A line number counts only together with two names, because
              finance may number its rows again.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Columns with the same text.
    same = same_keys(cells, line)
    # Too few names are the same.
    if len(same & NAMES) < NAMES_MIN:
        # Another line.
        return 0
    # Points of the columns.
    total = sum(WEIGHTS[key] for key in same)
    # The same number decides between lines that look alike.
    if same_number(cells, line):
        # Above every other.
        return SAME_NUMBER + total
    # Enough in common.
    return total if total >= POINTS_MIN else 0


def ranked(rows: list[dict[str, Cell]], lines: list[LCLine]) -> list[tuple[int, int]]:
    """Purpose:  Every row and line that fit, best first.
    Inputs:   rows - of the new version; lines - of the plan.
    Output:   (row index, line index); on equal points in the order of the file.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Points of each combination, the most first.
    scored = [
        (-points(cells, line), index, place)
        for index, cells in enumerate(rows)
        for place, line in enumerate(lines)
    ]
    # Without those that do not fit.
    return [(index, place) for score, index, place in sorted(scored) if score]


def best_pairs(candidates: list[tuple[int, int]]) -> dict[int, int]:
    """Purpose:  Give each row and each line at most one partner.
    Inputs:   candidates - the result of ranked.
    Output:   row index to line index.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Row to line.
    found: dict[int, int] = {}
    # Best first.
    for index, place in candidates:
        # Both still free.
        if index not in found and place not in found.values():
            # Together.
            found[index] = place
    # All pairs.
    return found


def pair(rows: list[dict[str, Cell]], lines: list[LCLine]) -> tuple[dict[int, LCLine], list[LCLine]]:
    """Purpose:  Pair the rows of a new version with the lines, best fit first.
    Inputs:   rows - the read rows; lines - the lines that are not removed.
    Output:   (row index to line, the lines without a row).
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Row to line, best fit first.
    found = best_pairs(ranked(rows, lines))
    # Lines no row fits.
    left = [line for place, line in enumerate(lines) if place not in found.values()]
    # Pairs and the rest.
    return {index: lines[place] for index, place in found.items()}, left
