"""Module: financing / finding the LC line of a quote.
A quote names its line by the number of the system, by the contract number, or by bank, supplier, vessel,
amount and quantity. What does not fit is shown to a person, never guessed.
Scope: decisions D30, D43; BRD S4-A04
"""

import re
from decimal import Decimal

from apps.financing.quote_text import Block
from apps.plan.cells import CENT_STEP, scale_in
from apps.plan.fields import vessel_name
from apps.plan.lines import supplier_of
from apps.plan.models import LCLine
from apps.plan.money import value_of
from apps.plan.names import is_near, words_of
from apps.plan.totals import mt
from apps.trades.currency import currency_in
from apps.trades.links import bare_number
from apps.trades.values import first_number

# An amount is often written as "up to": the value may be this much below or above it.
BELOW, ABOVE = Decimal("0.90"), Decimal("1.01")
# A word beside a vessel that is no name: prefix, "to be named", a month or a year.
NO_NAME = re.compile(
    # Prefix or not yet named.
    r"mt|mv|m|v|t|vessel|tb[acdn]|to|be|named|nominated|"
    # Month.
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*|"
    # Day or year.
    r"\d+"
)


def record_fit(written: str, record) -> tuple[bool, str] | None:
    """Purpose:  Compare a written name with a bank or a supplier.
    Inputs:   written; record - or None.
    Output:   (fits, name in the system), or None when the line has none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Nothing to compare with.
    return (is_near(written, record), str(record)) if record else None


def vessel_fit(written: str, line: LCLine) -> tuple[bool, str] | None:
    """Purpose:  Compare a written vessel with that of a line.
    Inputs:   written - can have the shipment period behind it; line.
    Output:   (fits, vessel of the line), or None when one of them has no name yet.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Words of the vessel without its prefix.
    name, said = vessel_name(line), words_of(written)
    # For example "MT".
    words = list(filter(lambda word: word not in {"mt", "mv"}, words_of(name)))
    # All words together, in one text with clear borders.
    fits = f" {' '.join(words)} " in f" {' '.join(said)} "
    # An email can name the month only.
    is_named = any(not NO_NAME.fullmatch(word) for word in said)
    # Both sides need a name.
    return (fits, name) if words and (fits or is_named) else None


def amount_fit(written: str, line: LCLine) -> tuple[bool, str] | None:
    """Purpose:  Compare a written amount with the value of a line.
    Inputs:   written - for example "Up to USD 8.50 Million"; line.
    Output:   (fits, value of the line), or None when one of them is not known.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Both values.
    value, number = value_of(line), first_number(written)
    # Not known.
    if value is None or number is None:
        # No answer.
        return None
    # Full amount and its currency.
    amount, code = number * scale_in(written), currency_in(written) or line.currency
    # Near enough and the same money.
    fits = code == line.currency and amount * BELOW <= value <= amount * ABOVE
    # With the value of the line.
    return fits, f"{line.currency} {value.quantize(CENT_STEP):,.2f}"


def qty_fit(written: str, line: LCLine) -> tuple[bool, str] | None:
    """Purpose:  Compare a written quantity with that of a line.
    Inputs:   written; line.
    Output:   (fits, quantity of the line), or None when one of them is not known.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Both numbers.
    number = first_number(written)
    # The same number.
    return (number == line.quantity_mt, f"{mt(line.quantity_mt)} MT") if number and line.quantity_mt else None


def number_of(line: LCLine) -> str:
    """Purpose:  The contract number of a line.
    Inputs:   line.
    Output:   number of its trade, or "".
    Errors:   none.
    Security: none.
    Scope:    decision D30
    """
    # Of the trade, if it has one.
    return getattr(line.trade, "contract_reference", "")


def contract_fit(written: str, line: LCLine) -> tuple[bool, str] | None:
    """Purpose:  Compare a written contract number with that of a line.
    Inputs:   written; line.
    Output:   (fits, number of the trade), or None when the trade has none yet.
    Errors:   none.
    Security: none.
    Scope:    decision D30
    """
    # The number of the trade.
    number = number_of(line)
    # With and without the prefix of the seller.
    return (bare_number(written) == bare_number(number), number) if number else None


# Name in a sentence and comparison of each value that names an LC.
CHECKS = {
    "contract": ("the contract", contract_fit),
    "bank": ("the LC bank", lambda written, line: record_fit(written, line.bank)),
    "supplier": ("the supplier", lambda written, line: record_fit(written, supplier_of(line))),
    "vessel": ("the vessel", vessel_fit),
    "amount": ("the amount", amount_fit),
    "qty": ("the quantity", qty_fit),
}


def answers_for(block: Block, line: LCLine) -> dict[str, tuple[bool, str]]:
    """Purpose:  Compare everything a quote says about its LC with a line.
    Inputs:   block; line.
    Output:   (fits, value of the line) by key; only for values that both have.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Each value the email names.
    found = {key: CHECKS[key][1](block.named[key], line) for key in CHECKS.keys() & block.named.keys()}
    # In the usual order, without those the line does not have.
    return {key: found[key] for key in CHECKS if found.get(key)}


def doubt_of(key: str, block: Block, line: LCLine, known: str) -> str:
    """Purpose:  One difference in words.
    Inputs:   key - of the value; block; line; known - value of the line.
    Output:   one sentence.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Both values.
    return f'The email names {CHECKS[key][0]} "{block.named[key][:80]}". {line} has {known}.'


def compare(block: Block, line: LCLine) -> tuple[set[str], list[str]]:
    """Purpose:  Sort what a quote says into what fits a line and what does not.
    Inputs:   block; line.
    Output:   (keys that fit, one sentence for each that does not).
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Every value.
    found = answers_for(block, line)
    # What fits.
    keys = {key for key, (fits, _known) in found.items() if fits}
    # What does not.
    return keys, [doubt_of(key, block, line, known) for key, (fits, known) in found.items() if not fits]


def is_enough(keys: set[str], narrowed: bool) -> bool:
    """Purpose:  Say whether a quote names its line well enough.
    Inputs:   keys - what fits; narrowed - only lines that were asked for are compared.
    Output:   True with the bank and the amount or quantity, or when narrowed.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Without a request, the size of the LC must fit too.
    return narrowed or ("bank" in keys and bool(keys & {"amount", "qty"}))


def fits_alone(block: Block, line: LCLine, narrowed: bool) -> bool:
    """Purpose:  Say whether a line fits everything a quote says, and enough of it.
    Inputs:   block; line; narrowed - see is_enough.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # What fits and what does not.
    keys, doubts = compare(block, line)
    # No difference.
    return not doubts and is_enough(keys, narrowed)


def by_values(block: Block, lines: list[LCLine], narrowed: bool) -> LCLine | None:
    """Purpose:  The one line that fits everything a quote says.
    Inputs:   block; lines; narrowed - see is_enough.
    Output:   the line, or None when none or several fit.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Without a difference.
    found = [line for line in lines if fits_alone(block, line, narrowed)]
    # Only one.
    return found[0] if len(found) == 1 else None


def by_contract(block: Block, lines: list[LCLine]) -> LCLine | None:
    """Purpose:  The line of a named contract.
    Inputs:   block - with a contract number; lines.
    Output:   its only open line, also when a value differs; with several the one that fits; else None.
    Errors:   none.
    Security: none.
    Scope:    decision D30
    """
    # Lines with this number.
    found = [line for line in lines if contract_fit(block.named["contract"], line) == (True, number_of(line))]
    # One line of the contract is enough; a difference in it is shown as a doubt.
    return found[0] if len(found) == 1 else by_values(block, found, narrowed=True)


def line_for(block: Block, lines: list[LCLine], narrowed: bool) -> LCLine | None:
    """Purpose:  Find the line of a quote.
    Inputs:   block; lines - open lines; narrowed - only lines that were asked for.
    Output:   the line or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Named by its number.
    if block.line_id is not None:
        # That line or none.
        return {line.pk: line for line in lines}.get(block.line_id)
    # Named by its contract.
    if "contract" in block.named:
        # Only its lines.
        return by_contract(block, lines)
    # By its values.
    return by_values(block, lines, narrowed)
