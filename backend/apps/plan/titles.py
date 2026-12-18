"""Module: plan / the column titles of an Excel sheet.
Gives every column one title of its own, also when a title is used twice in a row or a group name stands
above it.
Scope: decision D43
"""

from collections import Counter

from apps.masters.workbook import plain
from apps.plan.book import Sheet

# Rows in which the titles can be.
TITLE_ROWS = 30


def neat(cell) -> str:
    """Purpose:  A cell as one line of text.
    Inputs:   cell - any cell.
    Output:   text with single spaces.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Line breaks inside a title become spaces.
    return " ".join(plain(cell).split())


def same_title(cell) -> str:
    """Purpose:  A column title in the form it is compared in.
    Inputs:   cell - any cell.
    Output:   small letters, single spaces.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Case does not count.
    return neat(cell).lower()


def titles_of_row(sheet: Sheet, index: int) -> list[str]:
    """Purpose:  The titles in one row as written.
    Inputs:   sheet; index - the row.
    Output:   text by column; a title merged over several columns counts once.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Text by column, empty where a cell to the left was merged over it.
    return [
        "" if sheet.copies.get((index, place), (None,))[0] == index else neat(cell)
        for place, cell in enumerate(sheet.rows[index])
    ]


def groups_of_row(sheet: Sheet, index: int) -> list[str]:
    """Purpose:  The group name above each column.
    Inputs:   sheet; index - the title row.
    Output:   text by column, from the row above; a name counts until the next one.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Nothing above.
    if index == 0:
        # No groups.
        return [""] * len(sheet.rows[0])
    # Names so far.
    names, last = [], ""
    # From left to right.
    for cell in sheet.rows[index - 1]:
        # A new name, or the last one again.
        last = neat(cell) or last
        # For this column.
        names.append(last)
    # By column.
    return names


def numbered(names: list[str]) -> list[str]:
    """Purpose:  Number the names that repeat.
    Inputs:   names - texts.
    Output:   texts; the second "Rate" becomes "Rate (2)".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Seen so far.
    seen, done = Counter(), []
    # In order.
    for name in names:
        # Once more.
        seen[name.lower()] += 1
        # From the second on with a number; an empty title stays empty.
        done.append(f"{name} ({seen[name.lower()]})" if name and seen[name.lower()] > 1 else name)
    # Done.
    return done


def with_group(title: str, group: str, used: Counter) -> str:
    """Purpose:  Put the group name in front of a title that repeats.
    Inputs:   title; group - name above it; used - how often each title is there.
    Output:   the title, unique when the group names differ.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Repeats, and has a group.
    is_shared = bool(title and group) and used[title.lower()] > 1
    # With its group.
    return f"{group} / {title}" if is_shared else title


def labels(sheet: Sheet, index: int) -> list[str]:
    """Purpose:  The titles of a row so that each one stands for one column.
    Inputs:   sheet; index - of the row.
    Output:   titles; a repeated one has its group name in front, or a number behind.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # As written.
    titles = titles_of_row(sheet, index)
    # How often each is there.
    used = Counter(title.lower() for title in titles)
    # With their groups.
    pairs = zip(titles, groups_of_row(sheet, index), strict=True)
    # Numbered where that is not enough.
    return numbered([with_group(title, group, used) for title, group in pairs])


def title_rows(sheet: Sheet) -> range:
    """Purpose:  The rows in which the titles can be.
    Inputs:   sheet.
    Output:   row indexes.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Only the first rows.
    return range(min(len(sheet.rows), TITLE_ROWS))


def titles_in(sheet: Sheet) -> set[str]:
    """Purpose:  The titles in the first rows of a sheet.
    Inputs:   sheet.
    Output:   titles as compared.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # All of them.
    return {label.lower() for index in title_rows(sheet) for label in labels(sheet, index)}
