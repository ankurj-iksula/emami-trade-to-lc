"""Module: financing / currency and charge wording of a quote.
Reads which currency a bank quoted in and keeps its handling or minimum charge as written. The system
converts nothing: for a quote that is not in US dollars, Treasury records the USD value by hand.
Scope: SOW step 4, BRD S4-A04, P-M21; defaults Q17, Q-P-M21-1 in docs/OPEN_QUESTIONS.md
"""

from decimal import Decimal

from apps.trades.currency import CODES, currency_in
from apps.trades.values import first_number

# Longest charge wording kept, and longest currency name kept when the code is not known.
WORDING_LIMIT, CURRENCY_LIMIT = 500, 20
# Largest charge accepted, in US dollars.
CHARGE_LIMIT = Decimal("1e10")


def charge_wording(values: dict[str, str]) -> str:
    """Purpose:  The charge as the bank wrote it.
    Inputs:   values - the reply's values by reader key.
    Output:   the charge text, and the confirmation cost text when that names an amount of money.
    Errors:   none.
    Security: none.
    Scope:    default Q17
    """
    # The confirmation cost is a percent; money in it is a charge.
    cost = values.get("confirmation_cost_pct", "")
    # Non-empty parts only.
    parts = [values.get("charges", "").strip(), cost.strip() if currency_in(cost) else ""]
    # One text.
    return "; ".join(part for part in parts if part)[:WORDING_LIMIT]


def stated_currency(values: dict[str, str]) -> str:
    """Purpose:  What a bank states as its quote currency.
    Inputs:   values - the reply's values by reader key.
    Output:   an ISO code, the bank's own words when the currency is not known, or "".
    Errors:   none.
    Security: OWASP A04 - an unknown currency is never taken as US dollars.
    Scope:    default Q-P-M21-1
    """
    # As written.
    stated = values.get("quote_currency", "").strip()
    # A code standing alone, one inside a text, or the words.
    return currency_code(stated) or currency_in(stated) or stated[:CURRENCY_LIMIT]


def quote_currency(values: dict[str, str], wording: str) -> str:
    """Purpose:  The currency a bank quoted in.
    Inputs:   values - the reply's values by reader key; wording - the charge as written.
    Output:   an ISO code; a currency other than USD wins over USD. The bank's own words when the
              currency it states is not known, and "" when it states none.
    Errors:   none.
    Security: OWASP A04 - an unknown currency is never taken as US dollars.
    Scope:    default Q-P-M21-1
    """
    # What the bank states, then what its charge is written in.
    named = [stated_currency(values), currency_in(wording) or ""]
    # Another currency anywhere needs Treasury.
    foreign = [currency for currency in named if currency not in ("", "USD")]
    # Else US dollars when named at all.
    return foreign[0] if foreign else max(named)


def charge_terms(values: dict[str, str]) -> dict:
    """Purpose:  The currency and charge columns of a bank reply.
    Inputs:   values - the reply's values by reader key.
    Output:   currency, charge_text, remarks (the charge as written) and an empty charge_usd.
    Errors:   none.
    Security: none.
    Scope:    defaults Q17, Q-P-M21-1
    """
    # As written.
    wording = charge_wording(values)
    # The remarks start with the bank's wording; only Treasury enters the USD value.
    return {
        "currency": quote_currency(values, wording),
        "charge_text": wording,
        "remarks": wording,
        "charge_usd": None,
    }


def currency_code(text: str) -> str:
    """Purpose:  Read a currency Treasury typed on a quote.
    Inputs:   text - for example "EUR".
    Output:   the ISO code, or "" when it is not one.
    Errors:   none.
    Security: OWASP A03 - known codes only.
    Scope:    default Q-P-M21-1
    """
    # Capitals.
    code = text.strip().upper()
    # A real code only.
    return code if code in CODES else ""


def usd_amount(text: str) -> Decimal | None:
    """Purpose:  Read a charge in US dollars Treasury typed.
    Inputs:   text - for example "1,250.00".
    Output:   the amount with 2 decimals, or None when none is written or another currency is named.
    Errors:   none.
    Security: OWASP A03 - range checked before it is stored.
    Scope:    default Q-P-M21-1
    """
    # First number.
    amount = first_number(text)
    # Dollars only, in a sensible range.
    if amount is None or amount >= CHARGE_LIMIT or currency_in(text) not in (None, "USD"):
        # Not usable.
        return None
    # Cents.
    return amount.quantize(Decimal("0.01"))
