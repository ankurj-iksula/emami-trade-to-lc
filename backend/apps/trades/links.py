"""Module: trades / which trade a document belongs to.
The rules every step uses to link an incoming document: the seller's contract number first, then the
broker's TC number, each as a whole word. Only a single matching trade links; with none or several
the document waits in the unlinked list for a user. Nothing is guessed.
Scope: BRD S1-F01, S2-A01, S3-F09; defaults Q3, Q-S3-F09-1 in docs/OPEN_QUESTIONS.md
"""

import re

from django.db.models import Q

from apps.trades.models import Trade

# Most trades whose TC number is looked for in a text.
TC_SEARCH_LIMIT = 500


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
    as_read = Q(
        **read,
        contract__extraction__fields__edited_value="",
        contract__extraction__fields__extracted_value__iexact=number,
    )
    # Corrected by the user.
    corrected = Q(**read, contract__extraction__fields__edited_value__iexact=number)
    # On the trade, or on its contract.
    return Q(contract_reference__iexact=number) | as_read | corrected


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
