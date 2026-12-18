"""Module: trades / which trade a document belongs to.
The rules every step uses to link an incoming document: the seller's contract number first, then the
broker's TC number, each as a whole word. Only a single matching trade links; with none or several
the document waits in the unlinked list for a user. Nothing is guessed.
Scope: BRD S1-F01, S2-A01, S3-F09; defaults Q3, Q-S3-F09-1 in docs/OPEN_QUESTIONS.md
"""

import re
from functools import reduce
from operator import or_

from django.db.models import Q

from apps.trades.models import Trade

# Most trades whose TC number is looked for in a text.
TC_SEARCH_LIMIT = 500
# A contract number with the seller's short prefix, for example 520/20431600.
PREFIXED = re.compile(r"\d{1,4}\s*/\s*(\d{6,})")
# The same number without its prefix.
BARE = re.compile(r"\d{6,}")


def spellings(number: str) -> list[tuple[str, str]]:
    """Purpose:  The ways one contract number can be written.
    Inputs:   number - a contract number.
    Output:   (lookup, value) pairs for a text column.
    Errors:   none.
    Security: OWASP A03 - values are bound by the ORM; only digits reach the pattern.
    Scope:    default Q-S1-F01-1 (D30: "20431600" and "520/20431600" are one number)
    """
    # Without spaces around it.
    number = number.strip()
    # With a prefix: as written, or without the prefix.
    prefixed = PREFIXED.fullmatch(number)
    # Either text.
    if prefixed:
        # Two spellings.
        return [("iexact", number), ("iexact", prefixed.group(1))]
    # A bare number can be written with any prefix; any other number only as it is.
    with_prefix = [("iregex", rf"^[0-9]{{1,4}} */ *{number}$")] if BARE.fullmatch(number) else []
    # Both.
    return [("iexact", number), *with_prefix]


def written_in(column: str, number: str) -> Q:
    """Purpose:  The condition "this column holds this contract number", in any spelling.
    Inputs:   column - the column path; number - a contract number.
    Output:   the query condition.
    Errors:   none.
    Security: see spellings.
    Scope:    default Q-S1-F01-1
    """
    # One condition per spelling, joined with "or".
    return reduce(or_, (Q(**{f"{column}__{lookup}": value}) for lookup, value in spellings(number)))


def bare_number(number: str) -> str:
    """Purpose:  A contract number in one spelling: no spaces, small letters, no seller's prefix.
    Inputs:   number - a contract number.
    Output:   "20431600" for "520 / 20431600"; any other number without its spaces.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F01-1
    """
    # Behind the prefix, where there is one.
    return PREFIXED.sub(r"\1", tight(number)) if PREFIXED.fullmatch(tight(number)) else tight(number)


def tight(number: str) -> str:
    """Purpose:  A number in small letters without spaces.
    Inputs:   number - a contract number.
    Output:   the text.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F01-1
    """
    # No spaces at all.
    return "".join(number.lower().split())


def is_same_number(left: str, right: str) -> bool:
    """Purpose:  Say whether two contract numbers are the same, with or without the seller's prefix.
    Inputs:   left, right - contract numbers.
    Output:   True for equal numbers, and when only one of them has the prefix.
    Errors:   none.
    Security: none.
    Scope:    default Q-S1-F01-1 (two different prefixes stay two contracts)
    """
    # As written, or one of them without its prefix.
    return tight(left) in (tight(right), bare_number(right)) or bare_number(left) == tight(right)


def names_number(number: str, texts: list[str]) -> bool:
    """Purpose:  Say whether a text names a document number as a whole word.
    Inputs:   number - the number; texts - subject, body and references.
    Output:   True when it is named; "TC-1" is not named by "TC-12" or "TC-1-A".
    Errors:   none.
    Security: OWASP A03 - the number is escaped before use in a pattern.
    Scope:    default Q3
    """
    # An empty number is never named.
    if not number.strip():
        # No match.
        return False
    # No letter, digit or joined part on either side.
    pattern = rf"(?<![\w/-]){re.escape(number.strip())}(?![\w]|[/-]\w)"
    # Any text.
    return any(re.search(pattern, text or "", re.IGNORECASE) for text in texts)


def only_one(trades) -> Trade | None:
    """Purpose:  Give the trade when exactly one matched; never pick among several.
    Inputs:   trades - the matching trades.
    Output:   the single trade, or None.
    Errors:   none.
    Security: none.
    Scope:    defaults Q3, Q-S3-F09-1 (a person decides rather than the system guessing)
    """
    # Distinct trades by id.
    distinct = {trade.pk: trade for trade in trades}
    # One, or none.
    return next(iter(distinct.values())) if len(distinct) == 1 else None


def same_number(number: str) -> Q:
    """Purpose:  The condition "this trade has this contract number", approved or still in review.
    Inputs:   number - a contract number.
    Output:   the query condition.
    Errors:   none.
    Security: OWASP A03 - values are bound by the ORM.
    Scope:    defaults Q3, Q-S3-F09-1
    """
    # Number in the contract's own reading: the user's correction, else as read.
    read = {"contract__extraction__fields__key": "contractNo"}
    # As read and not corrected.
    as_read = Q(**read, contract__extraction__fields__edited_value="") & written_in(
        "contract__extraction__fields__extracted_value", number
    )
    # Corrected by the user.
    corrected = Q(**read) & written_in("contract__extraction__fields__edited_value", number)
    # On the trade, or on its contract.
    return written_in("contract_reference", number) | as_read | corrected


def trade_by_contract(numbers: list[str]) -> Trade | None:
    """Purpose:  The one trade that has one of these contract numbers.
    Inputs:   numbers - contract numbers written in the document.
    Output:   the trade, or None for no match or several.
    Errors:   none.
    Security: none.
    Scope:    defaults Q3, Q-S3-F09-1 (first key: the contract number)
    """
    # Written numbers only.
    wanted = [number.strip() for number in numbers if number.strip()]
    # Nothing to look for.
    if not wanted:
        # No match.
        return None
    # Any of the numbers.
    condition = Q()
    # One condition per number.
    for number in wanted:
        # This number.
        condition |= same_number(number)
    # Two are enough to know it is not one.
    return only_one(Trade.objects.filter(condition).distinct()[:2])


def trade_by_tc(texts: list[str]) -> Trade | None:
    """Purpose:  The one trade whose TC number a text names.
    Inputs:   texts - references, subject and body.
    Output:   the trade, or None for no match or several.
    Errors:   none.
    Security: none.
    Scope:    defaults Q3, Q-S3-F09-1 (second key: the TC number)
    """
    # Newest trades with a TC number.
    candidates = Trade.objects.exclude(tc_reference="").order_by("-created_at", "-pk")[:TC_SEARCH_LIMIT]
    # Every trade whose number appears; one is needed.
    return only_one(trade for trade in candidates if names_number(trade.tc_reference, texts))
