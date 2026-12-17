"""Module: reports / small value helpers.
Turn stored values into screen values: a related record that may be missing, empty text as null,
null as empty text and a stored number as a float.
Scope: MIS
"""

from django.core.exceptions import ObjectDoesNotExist


def related(record, name: str):
    """Purpose:  Read a one-to-one related record that may not exist.
    Inputs:   record - model instance; name - related name.
    Output:   the related record, or None.
    Errors:   none.
    Security: none.
    Scope:    MIS (records of later steps may not exist yet)
    """
    try:
        # Related row.
        return getattr(record, name)
    except ObjectDoesNotExist:  # failure path
        # Not there yet.
        return None


def blank_none(text: str) -> str | None:
    """Purpose:  Empty text as None.
    Inputs:   text - stored text.
    Output:   the text, or None when empty.
    Errors:   none.
    Security: none.
    Scope:    MIS (screen shows null for missing values)
    """
    # Empty becomes None.
    return text or None


def blank_text(value) -> str:
    """Purpose:  A value as text, None as "".
    Inputs:   value - any value or None.
    Output:   text.
    Errors:   none.
    Security: none.
    Scope:    MIS
    """
    # None becomes empty text.
    return "" if value is None else str(value)


def as_float(value) -> float:
    """Purpose:  A stored number as float, None as 0.
    Inputs:   value - Decimal, number or None.
    Output:   float.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F05, S6-F06
    """
    # None counts as zero.
    return 0.0 if value is None else float(value)
