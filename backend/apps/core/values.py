"""Module: core / small readers and writers of single values, shared by the JSON shapes.
Scope: frontend API_CONTRACT rules 1 and 2
"""

# Longest id that is looked up.
ID_DIGITS = 12


def record_id(value) -> int:
    """Purpose:  Read the id of a record a request names.
    Inputs:   value - the id as the screen sent it.
    Output:   the number, or 0, which no record has.
    Errors:   none.
    Security: OWASP A03 - digits only, of a limited length.
    Scope:    infra
    """
    # As text.
    text = str(value)
    # Digits only.
    return int(text) if text.isdecimal() and len(text) <= ID_DIGITS else 0


def ident(pk) -> str | None:
    """Purpose:  An id for the screen.
    Inputs:   pk - the key of a record, or None.
    Output:   the id as text, or None.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # None stays None.
    return None if pk is None else str(pk)


def mail_ref(prefix: str, pk) -> str | None:
    """Purpose:  The id of an email or file for the screen.
    Inputs:   prefix - for example "in" or "att"; pk - its key, or None.
    Output:   for example "in-12", or None.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # None stays None.
    return None if pk is None else f"{prefix}-{pk}"


def as_number(value) -> float | None:
    """Purpose:  A stored number for the screen.
    Inputs:   value - a decimal, or None.
    Output:   the number, or None.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # None stays None.
    return None if value is None else float(value)


def iso_day(value) -> str | None:
    """Purpose:  A date for the screen.
    Inputs:   value - a date, or None.
    Output:   ISO date, or None.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # None stays None.
    return None if value is None else value.isoformat()


def iso_minute(value) -> str | None:
    """Purpose:  A time for the screen.
    Inputs:   value - a date with time, or None.
    Output:   ISO text to the minute, or None.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # None stays None.
    return None if value is None else value.isoformat(timespec="minutes")


def as_dict(value) -> dict:
    """Purpose:  Read an object a request sent.
    Inputs:   value - anything.
    Output:   the object, or {} for any other type.
    Errors:   none.
    Security: OWASP A03 - other types count as empty.
    Scope:    infra
    """
    # Objects only.
    return value if isinstance(value, dict) else {}
