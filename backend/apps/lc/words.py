"""Module: lc / amount in words.
Writes an LC amount in English words from the same figure as 32B, so words and figures always
match. Pure functions, no database access.
Scope: BRD S5-F09, S5-W15 (amount in words must match the amount in figures)
"""

from decimal import ROUND_HALF_UP, Decimal

# Words for 0 to 19.
SMALL = (
    "Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen",
)  # fmt: skip
# Words for the tens, from twenty.
TENS = ("Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")
# Scale words, largest first.
SCALES = ((10**9, "Billion"), (10**6, "Million"), (1000, "Thousand"))


def below_hundred(number: int) -> str:
    """Purpose:  Words for a whole number from 0 to 99.
    Inputs:   number - 0 to 99.
    Output:   the words, for example "Seventy Four".
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09
    """
    # Under twenty has its own word.
    if number < len(SMALL):
        # One word.
        return SMALL[number]
    # Tens word and the rest.
    tens, rest = divmod(number, 10)
    # "Seventy" or "Seventy Four".
    return TENS[tens - 2] + (f" {SMALL[rest]}" if rest else "")


def below_thousand(number: int) -> str:
    """Purpose:  Words for a whole number from 1 to 999.
    Inputs:   number - 1 to 999.
    Output:   the words, for example "One Hundred Seventy Four".
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09
    """
    # Hundreds and the rest.
    hundreds, rest = divmod(number, 100)
    # Hundreds part, when there is one.
    head = f"{SMALL[hundreds]} Hundred" if hundreds else ""
    # Both parts, without empty ones.
    return " ".join(part for part in (head, below_hundred(rest) if rest else "") if part)


def scale_part(count: int, name: str) -> str:
    """Purpose:  Words for one scale of a number, for example "One Million".
    Inputs:   count - 0 to 999; name - the scale word, or "" for the last part.
    Output:   the words; "" when count is 0.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09
    """
    # Empty scales are left out.
    return f"{below_thousand(count)} {name}".strip() if count else ""


def whole_words(number: int) -> str:
    """Purpose:  Words for a whole number below one trillion.
    Inputs:   number - 0 or more.
    Output:   the words, for example "One Million One Hundred Seventy Four Thousand".
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09
    """
    # Zero alone reads "Zero".
    if not number:
        # The word.
        return SMALL[0]
    # Parts, largest scale first.
    parts = []
    # Take each scale off the top.
    for size, name in SCALES:
        # How many of this scale, and what is left.
        count, number = divmod(number, size)
        # Words for this scale.
        parts.append(scale_part(count, name))
    # Last part below a thousand; empty parts dropped.
    return " ".join(filter(None, (*parts, scale_part(number, ""))))


def amount_in_words(amount: Decimal, currency: str = "USD") -> str:
    """Purpose:  The LC amount in words, with cents when there are any.
    Inputs:   amount - the amount in figures; currency - ISO code.
    Output:   for example "USD One Million One Hundred Seventy Four Thousand Only".
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09, S5-W15
    """
    # Cents rounded like the figure on 32B.
    cents_total = int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    # Whole units and cents.
    whole, cents = divmod(cents_total, 100)
    # Cents part only when not zero.
    tail = f" and Cents {below_hundred(cents)}" if cents else ""
    # Full sentence.
    return f"{currency} {whole_words(whole)}{tail} Only"
