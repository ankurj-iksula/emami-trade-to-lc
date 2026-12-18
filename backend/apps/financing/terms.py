"""Module: financing / what a go-ahead was given for.
An approved quote can go to another trade. The supplier, LC bank, amount, payment and commodity are kept with
the go-ahead, so that a person sees what is different there.
Scope: decision D42
"""

from apps.plan.fields import payment_text
from apps.plan.lines import supplier_of
from apps.plan.models import LCLine
from apps.plan.money import value_of

# Name of each term in a sentence.
NAMES = {
    "supplier": "supplier",
    "bank": "LC bank",
    "amount": "amount",
    "payment": "payment",
    "commodity": "commodity",
}


def record_term(record) -> list[str]:
    """Purpose:  A master record as a term.
    Inputs:   record - or None.
    Output:   [id, name]; empty texts for none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Its id decides, its name is shown.
    return [str(record.pk), str(record)] if record else ["", ""]


def text_term(text: str) -> list[str]:
    """Purpose:  A text as a term.
    Inputs:   text.
    Output:   [text, text].
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Compared as it is shown.
    return [text, text]


def commodity_term(line: LCLine) -> list[str]:
    """Purpose:  The commodity of a line as a term.
    Inputs:   line.
    Output:   [id of the Commodity Master, name]; empty when it is not in the master.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Of the trade, else of the plan.
    return record_term(getattr(line.trade, "commodity_master", None) or line.commodity)


def terms_of(line: LCLine) -> dict[str, list[str]]:
    """Purpose:  What a go-ahead for a line covers.
    Inputs:   line.
    Output:   [what is compared, what is shown] by term.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # The amount with its currency.
    value = value_of(line)
    # Each term.
    return {
        "supplier": record_term(supplier_of(line)),
        "bank": record_term(line.bank),
        "amount": text_term(f"{line.currency} {value:,.2f}" if value is not None else ""),
        "payment": text_term(payment_text(line)),
        "commodity": commodity_term(line),
    }


def difference(name: str, old: list[str], new: list[str]) -> str:
    """Purpose:  Compare one term.
    Inputs:   name - in a sentence; old, new - [what is compared, what is shown].
    Output:   for example "supplier: A, now B"; "" when it is the same or one side does not have it.
    Errors:   none.
    Security: none.
    Scope:    decision D42
    """
    # Known on both sides.
    is_known = bool(old[0] and new[0])
    # Different.
    return f"{name}: {old[1]}, now {new[1]}" if is_known and old[0] != new[0] else ""


def differences(line: LCLine, terms: dict) -> list[str]:
    """Purpose:  Compare a line with the terms of a go-ahead.
    Inputs:   line; terms - as stored with the go-ahead.
    Output:   one text for each difference, see difference.
    Errors:   none.
    Security: none.
    Scope:    decision D42
    """
    # What the line has now.
    now = terms_of(line)
    # Each term.
    found = [difference(name, terms.get(key, ["", ""]), now[key]) for key, name in NAMES.items()]
    # Different ones.
    return list(filter(None, found))
