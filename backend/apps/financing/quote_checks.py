"""Module: financing / what stops a bank's quote from being approved.
Every line with a quantity needs a complete quote that is still valid, and a quote that is not
in US dollars needs its USD value and the bank's own wording first. Plain sentences for the screen; the
system converts no currency.
Scope: SOW step 4, BRD S4-W06, S4-A06, S4-F08, P-M21;
       defaults Q-S4-F03-1, Q-S4-F08-1, Q-P-M21-1 in docs/OPEN_QUESTIONS.md
"""

from django.utils import timezone

from apps.extraction import review
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.terms import shown
from apps.trades.currency import currency_in

# The only currency LCs, charges and costs are kept in (BRD S5-F10, P-M21).
LC_CURRENCY = "USD"


def quote_of(line: BankAllocation) -> BankQuote | None:
    """Purpose:  The quote of an allocation line, if one arrived or was typed.
    Inputs:   line - the allocation line.
    Output:   the quote or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # A missing reverse one-to-one reads as None.
    return getattr(line, "quote", None)


def is_expired(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether a quote's validity date has passed.
    Inputs:   quote - the quote or None.
    Output:   True when the quote has a validity date before today.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F08; default Q-S4-F08-1
    """
    # Only a dated quote can expire.
    return bool(quote and quote.valid_until and quote.valid_until < timezone.localdate())


def validity_unread(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether the bank's reply states a validity that could not be read as a date.
    Inputs:   quote - the quote or None.
    Output:   True when the quote has no validity date but the reply it was read from has validity text.
    Errors:   none.
    Security: OWASP A04 - an unreadable validity is never taken as "no expiry".
    Scope:    BRD S4-W04, S4-F08; default Q-S4-F08-1
    """
    # A dated quote, a quote typed by hand or no quote: nothing unread.
    if quote is None or quote.valid_until or quote.extraction_id is None:
        # Nothing to flag.
        return False
    # Validity text as read from the reply (edited value wins); the stored date stays empty when unreadable.
    return bool(review.values_of(quote.extraction).get("valid_until", "").strip())


def banks_where(lines, test) -> list[str]:
    """Purpose:  The names of the banks whose line's quote passes a test.
    Inputs:   lines - allocation lines with bank and quote joined; test - function(quote or None).
    Output:   bank names in line order.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # One pass.
    return [line.bank.name for line in lines if test(quote_of(line))]


def is_foreign(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether a quote names a currency other than US dollars.
    Inputs:   quote - the quote or None.
    Output:   True when it does; a quote that names no currency is not foreign.
    Errors:   none.
    Security: none.
    Scope:    BRD P-M21; default Q-P-M21-1
    """
    # A named currency that is not the LC currency.
    return bool(quote and quote.currency and quote.currency != LC_CURRENCY)


def lacks_usd(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether a quote in another currency still has no USD value.
    Inputs:   quote - the quote or None.
    Output:   True when Treasury has to record the USD value.
    Errors:   none.
    Security: none.
    Scope:    BRD P-M21; default Q-P-M21-1
    """
    # Recorded by Treasury as the bank confirmed it.
    return is_foreign(quote) and quote.charge_usd is None


def lacks_wording(quote: BankQuote | None) -> bool:
    """Purpose:  Say whether the remarks of a quote in another currency miss the original figure.
    Inputs:   quote - the quote or None.
    Output:   True when the remarks do not name the currency together with an amount.
    Errors:   none.
    Security: none.
    Scope:    BRD P-M21; default Q-P-M21-1
    """
    # A quote in US dollars needs no note.
    if not is_foreign(quote):
        # Nothing missing.
        return False
    # The currency as a code, a symbol or the bank's own name for it.
    named = currency_in(quote.remarks) == quote.currency or quote.currency.lower() in quote.remarks.lower()
    # And the amount.
    return not (named and any(letter.isdigit() for letter in quote.remarks))


def currency_reasons(lines) -> list[str]:
    """Purpose:  Say which quotes in another currency are not ready.
    Inputs:   lines - allocation lines with bank and quote joined.
    Output:   reasons; empty when every quote is in US dollars or fully noted.
    Errors:   none.
    Security: OWASP A04 - a charge in another currency is never taken as US dollars.
    Scope:    BRD P-M21; default Q-P-M21-1
    """
    # USD value first.
    reasons = [
        f"{name}'s quote is not in USD. Record its charge in USD as confirmed by the bank."
        for name in banks_where(lines, lacks_usd)
    ]
    # Then the wording.
    return reasons + [
        f"Write the original wording of {name}'s charge, with its currency and amount, in the remarks."
        for name in banks_where(lines, lacks_wording)
    ]


def missing_terms(quote: BankQuote | None) -> list[str]:
    """Purpose:  The terms a bank did not give and Treasury has not typed yet.
    Inputs:   quote - the quote or None.
    Output:   their names; empty without a quote, because its funding code is asked for first.
    Errors:   none.
    Security: OWASP A04 - without a validity date an expired quote would go unseen.
    Scope:    defaults Q-S4-A04-2 (a missing value is entered by Treasury), Q-S4-F08-1
    """
    # The funding code comes first.
    if quote is None:
        # Nothing more to ask.
        return []
    # Each term and the values that give it; an unreadable validity has its own sentence.
    given = {
        "confirmation cost": (shown(quote.confirmation_cost_pct), quote.charge_text),
        "reference rate": (quote.reference_rate,),
        "validity date": (quote.valid_until, validity_unread(quote)),
    }
    # Those with no value at all; a cost of 0 is a value.
    return [name for name, values in given.items() if not any(values)]


def missing_reasons(lines) -> list[str]:
    """Purpose:  Ask Treasury for the terms that are missing from the quotes.
    Inputs:   lines - allocation lines with bank and quote joined.
    Output:   one reason for each bank; empty when every quote is complete.
    Errors:   none.
    Security: names of terms only, never a value.
    Scope:    default Q-S4-A04-2
    """
    # Bank and its missing terms.
    gaps = [(line.bank.name, missing_terms(quote_of(line))) for line in lines]
    # One sentence each.
    return [f"Enter by hand for {name}'s quote: {', '.join(terms)}." for name, terms in gaps if terms]


def quote_reasons(request: FinancingRequest) -> list[str]:
    """Purpose:  Say which bank lines cannot be approved because of their quote.
    Inputs:   request - the request.
    Output:   reasons; empty when every line with a quantity has a valid and complete quote.
    Errors:   none.
    Security: OWASP A04 - an expired quote, an unreadable validity or a line without a funding code is
              never approved.
    Scope:    BRD S4-W06; defaults Q-S4-F03-1, Q-S4-F08-1, Q-S4-A04-2, Q-P-M21-1
    """
    # Lines with a quantity, with bank and quote.
    lines = BankAllocation.objects.filter(request=request, active=True, allocated_mt__gt=0).select_related(
        "bank", "quote"
    )
    # Banks with no funding code yet.
    no_code = banks_where(lines, lambda quote: not getattr(quote, "funding_code", ""))
    # Banks whose quote has expired.
    late = banks_where(lines, is_expired)
    # Plain reasons.
    reasons = [f"No funding code yet from: {', '.join(no_code)}."] if no_code else []
    # Expired quotes need a new quote or an extension first.
    reasons += [f"Quote validity has passed for: {', '.join(late)}. Get a new quote first."] if late else []
    # A validity the bank wrote that could not be read is not taken as valid.
    reasons += [
        f"The validity date of {name}'s quote could not be read. Enter it by hand."
        for name in banks_where(lines, validity_unread)
    ]
    # Missing terms, then quotes in another currency.
    return reasons + missing_reasons(lines) + currency_reasons(lines)
