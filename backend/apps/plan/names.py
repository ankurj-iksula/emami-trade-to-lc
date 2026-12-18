"""Module: plan / finding a bank or a supplier by the name in an Excel file or a quote email.
Scope: decisions D31, D34
"""

import re

from apps.masters.models import Bank, Supplier
from apps.trades.supplier_link import plain as plain_name


def names_of(record) -> set[str]:
    """Purpose:  The names of a master record in the form they are compared in.
    Inputs:   record - a bank or a supplier.
    Output:   its filled name and short name.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Full and short name.
    return {plain_name(record.name), plain_name(record.short_name)} - {""}


def words_of(name: str) -> list[str]:
    """Purpose:  The words of a name in the form they are compared in.
    Inputs:   name.
    Output:   small letters and digits, without punctuation.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Each run of letters or digits.
    return re.findall(r"[^\W_]+", name.casefold())


def starts_same(one: list[str], two: list[str]) -> bool:
    """Purpose:  Say whether the shorter of two names is the start of the longer one.
    Inputs:   one, two - words of each.
    Output:   True or False; False for an empty one.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # Words of the shorter one.
    size = min(len(one), len(two))
    # The same start.
    return size > 0 and one[:size] == two[:size]


def is_near(text: str, record) -> bool:
    """Purpose:  Say whether one name starts with all words of the other.
    Inputs:   text - as written; record - a bank or supplier.
    Output:   True for "Alpha" or "Alpha Bank Ltd" and "Alpha Bank".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D43
    """
    # The written words.
    wanted = words_of(text)
    # Compared with both names of the record.
    return any(starts_same(wanted, words_of(name)) for name in (record.name, record.short_name))


def one_record(text: str, records: list) -> tuple:
    """Purpose:  Find the one record a name stands for.
    Inputs:   text - the name as written; records - the master records.
    Output:   (record, True) for the same name; (record, False) when only one record's name begins with the
              text, or the text with the record's name; else (None, False).
    Errors:   none.
    Security: none.
    Scope:    decision D31 (a near name is checked by a person)
    """
    # The name in the form it is compared in.
    name = plain_name(text)
    # The same name.
    same = [record for record in records if name in names_of(record)]
    # Else a name that starts the same way.
    found = same or list(filter(lambda record: is_near(text, record), records))
    # Only a clear one.
    return (found[0], bool(same)) if len(found) == 1 else (None, False)


def bank_named(text: str) -> tuple:
    """Purpose:  Find a bank of the Bank Master.
    Inputs:   text - the name as written.
    Output:   (bank or None, is it the same name).
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D34
    """
    # Banks in use only.
    return one_record(text, list(Bank.objects.filter(is_active=True)))


def supplier_named(text: str) -> tuple:
    """Purpose:  Find a supplier of the Supplier Master.
    Inputs:   text - the name as written.
    Output:   (supplier or None, is it the same name).
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Every supplier.
    return one_record(text, list(Supplier.objects.all()))


def bank_at(address: str) -> Bank | None:
    """Purpose:  The bank an email address belongs to.
    Inputs:   address - of the sender.
    Output:   the one active bank whose quote address has the same domain, or None.
    Errors:   none.
    Security: OWASP A01 - the exact domain, not a part of it.
    Scope:    decision D43
    """
    # The domain.
    domain = address.rpartition("@")[2].strip().lower()
    # Banks with it.
    found = [
        bank
        for bank in Bank.objects.filter(is_active=True)
        if domain and bank.rfq_email.lower().endswith(f"@{domain}")
    ]
    # Only one.
    return found[0] if len(found) == 1 else None
