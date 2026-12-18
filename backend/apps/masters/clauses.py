"""Module: masters / supplier lists for LC fields 46A and 47A.
A supplier keeps two lists, one entry per line: the documents required (46A) and the additional
conditions (47A). The older single clause list is still read and written for the screens that use
it: there a line that starts with 46A is a document and every other line is a condition.
Scope: SOW step 5 (supplier-specific standard clauses); BRD S5-F22; default Q-S5-A05-2
"""

import re

# A clause line marked for 46A or 47A, for example "46A: Commercial invoice in triplicate".
CLAUSE_TAG = re.compile(r"^\s*(46A|47A)\s*[:.\-]?\s*", re.IGNORECASE)
# Mark put before each document in the single clause list.
DOCUMENT_MARK = "46A: "


def entries(text: str) -> list[str]:
    """Purpose:  The entries of one stored list, one per line, trimmed, blank lines dropped.
    Inputs:   text - the stored text.
    Output:   list of entries.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Supplier Master)
    """
    # Trimmed non-blank lines.
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def split_clause(line: str) -> tuple[str, str]:
    """Purpose:  Say which SWIFT field one line of the single clause list belongs to.
    Inputs:   line - one clause line.
    Output:   ("46A" or "47A", clause text); an unmarked line is an additional condition (47A).
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F22; default Q-S5-A05-2
    """
    # Marked lines name their field.
    match = CLAUSE_TAG.match(line)
    # Unmarked lines are additional conditions.
    return (match.group(1).upper(), line[match.end() :].strip()) if match else ("47A", line.strip())


def split_clauses(lines: list[str]) -> dict[str, list[str]]:
    """Purpose:  Sort the lines of a single clause list into documents (46A) and conditions (47A).
    Inputs:   lines - clause lines.
    Output:   {"46A": [...], "47A": [...]}; empty texts are dropped.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F22 (screens that still send one clause list)
    """
    # Both fields start empty.
    found = {"46A": [], "47A": []}
    # Sort each line into its field, in order.
    for tag, text in map(split_clause, lines):
        # Keep non-empty texts only.
        found[tag] += [text] if text else []
    # Lists.
    return found


def joined_clauses(documents: list[str], conditions: list[str]) -> list[str]:
    """Purpose:  The single clause list of the older screens: documents marked 46A, then conditions.
    Inputs:   documents - 46A entries; conditions - 47A entries.
    Output:   list of clause lines; sorted back by split_clauses into the same two lists.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Supplier.clauses kept for the current screens)
    """
    # Documents carry their mark; conditions stay as they are.
    return [DOCUMENT_MARK + item for item in documents] + list(conditions)
