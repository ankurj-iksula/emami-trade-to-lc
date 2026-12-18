"""Module: lc / SWIFT codes of the banks named in an LC.
Looks a bank named in the contract or typed on the draft up in the Bank Master. A code is given only
when the name points to one bank; otherwise it stays empty for the user to type, and is never guessed.
Scope: SOW step 5 (Bank Master); BRD S5-F08; default Q-S5-F08-1
"""

import re

from apps.masters.models import Bank

# Everything between two words of a name.
BETWEEN = re.compile(r"[^a-z0-9]+")


def plain(text: str) -> str:
    """Purpose:  A bank name in small letters with single spaces, padded so whole words can be matched.
    Inputs:   text - the name as written.
    Output:   for example " test bank a ltd "; two spaces for an empty text.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F08
    """
    # Punctuation counts as a space.
    return f" {BETWEEN.sub(' ', str(text).casefold()).strip()} "


def is_named(row: Bank, written: str) -> bool:
    """Purpose:  Say whether a text names a bank.
    Inputs:   row - the Bank Master row; written - the text, from plain().
    Output:   True when the full name is in the text, or the text is the short name alone.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F08
    """
    # A short name inside a longer text proves nothing.
    return plain(row.name) in written or plain(row.short_name) == written


def named_rows(written: str) -> list[Bank]:
    """Purpose:  The Bank Master rows whose name is written in a text.
    Inputs:   written - the bank as named, from plain().
    Output:   the rows with the longest name found; branches of one bank come together.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F08
    """
    # Every bank the text names.
    found = [row for row in Bank.objects.all() if is_named(row, written)]
    # "Test Bank of India" wins over "Test Bank".
    longest = max([0, *(len(row.name) for row in found)])
    # Those rows.
    return list(filter(lambda row: len(row.name) == longest, found))


def one_code(rows: list[Bank], written: str) -> str:
    """Purpose:  The one SWIFT code of a bank's rows.
    Inputs:   rows - the bank's branches in the master; written - the bank as named, from plain().
    Output:   the code of the branch the text names, else the code all rows share, else "".
    Errors:   none.
    Security: OWASP A04 - no code is guessed between branches.
    Scope:    BRD S5-F08
    """
    # The branch the text names, else every row.
    chosen = list(filter(lambda row: row.branch and plain(row.branch) in written, rows)) or rows
    # Their codes.
    codes = {row.swift_code for row in chosen}
    # One code only.
    return codes.pop() if len(codes) == 1 else ""


def swift_of(text: str) -> str:
    """Purpose:  The SWIFT code of a bank named in an LC, from the Bank Master.
    Inputs:   text - the bank as the contract or the user names it.
    Output:   the code, or "" when the bank is not in the master or the name fits several codes.
    Errors:   none.
    Security: OWASP A04 - no code is guessed.
    Scope:    BRD S5-F08; default Q-S5-F08-1
    """
    # The text as whole words.
    written = plain(text)
    # No bank named, no code; else the code of that bank.
    return one_code(named_rows(written), written) if written.strip() else ""
