"""Module: trades / currency recognition.
Finds the ISO 4217 currency a text names. Any active code counts. A code that is also an English or
trade word (ALL, TOP, CAD for cash against documents) counts only right before an amount. A lone "$"
names no country, so it is not a currency here. Pure functions, no database access.
Scope: SOW steps 1-2 (price), step 5 (LC currency); BRD S5-F10; default Q-S5-F10-1
"""

import re

# Every active ISO 4217 currency code, as one text.
CODE_LIST = (
    # AED to BRL.
    "AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL "
    # BSD to EGP.
    "BSD BTN BWP BYN BZD CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP "
    # ERN to INR.
    "ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR "
    # IQD to LSL.
    "IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL "
    # LYD to NPR.
    "LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR "
    # NZD to SGD.
    "NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD "
    # SHP to UGX.
    "SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX "
    # USD to ZWG.
    "USD UYU UZS VED VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW ZWG "
)
# The same as a set.
CODES = frozenset(CODE_LIST.split())
# Codes that are also plain words or trade terms; they count only right before an amount.
WORDS = "ALL BAM BOB CAD COP CUP GEL LAK MAD MOP PEN RON SOS TOP TRY"
# The same as a set.
WORD_CODES = frozenset(WORDS.split())
# Codes that can only mean a currency.
CLEAR_CODES = CODES - WORD_CODES
# Codes the trade documents use, also read in small letters.
COMMON = re.compile(r"(?<![A-Za-z])(USD|EUR|INR|SGD|GBP|AED)(?![A-Za-z])", re.IGNORECASE)
# Any three capital letters standing alone, or joined to the amount.
CAPITALS = re.compile(r"(?<![A-Za-z])([A-Z]{3})(?![A-Za-z])")
# Three letters in any case right before an amount, for example "try 95,000".
BEFORE_AMOUNT = re.compile(r"(?<![A-Za-z])([A-Za-z]{3})\s*\d")
# Symbols and names written instead of a code: US dollar, euro, pound, rupee.
WRITTEN = (
    # US$ and US dollars.
    (re.compile(r"\bU\.?S\.?\s?(?:\$|DOLLARS?\b)", re.IGNORECASE), "USD"),
    # The euro sign and the word.
    (re.compile("\u20ac|\\bEUROS?\\b", re.IGNORECASE), "EUR"),
    # The pound sign.
    (re.compile("\u00a3"), "GBP"),
    # The rupee sign and "Rs".
    (re.compile("\u20b9|\\bRs\\b", re.IGNORECASE), "INR"),
)


def places_of(pattern: re.Pattern, code: str, text: str) -> list[tuple[int, str]]:
    """Purpose:  Where one pattern names a currency.
    Inputs:   pattern - what to look for; code - the code it means, or "" when it captures the code;
              text - document text.
    Output:   (position, code) pairs.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F10-1
    """
    # The given code, else the letters found.
    return [(match.start(), code or match.group(1).upper()) for match in pattern.finditer(text)]


def named_places(text: str) -> list[tuple[int, str]]:
    """Purpose:  Every currency a text names clearly, with its position.
    Inputs:   text - document text.
    Output:   (position, ISO code) pairs, unsorted; word-like codes left out.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F10-1
    """
    # Codes used every day, then any code in capitals.
    found = places_of(COMMON, "", text) + places_of(CAPITALS, "", text)
    # Symbols and names.
    for pattern, code in WRITTEN:
        # Each with the code it means.
        found += places_of(pattern, code, text)
    # Real codes that are not also words.
    return [(place, code) for place, code in found if code in CLEAR_CODES]


def currency_in(text: str) -> str | None:
    """Purpose:  The currency a text names.
    Inputs:   text - document text, for example "USD 1,174 per MT".
    Output:   the ISO code named first, or None when the text names no known currency.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F10-1
    """
    # Clear names first; the one written first wins.
    named = sorted(named_places(text or ""))
    # Else any code right before an amount.
    return named[0][1] if named else currency_before_amount(text or "")


def currency_before_amount(text: str) -> str | None:
    """Purpose:  The first currency code written right before an amount.
    Inputs:   text - document text, for example "thb 41,500" or "CAD 1,600".
    Output:   the ISO code, or None. A code that is also a word must be in capitals.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F10-1
    """
    # Three letters before a figure, as written.
    near = [match.group(1) for match in BEFORE_AMOUNT.finditer(text)]
    # A code in capitals counts as written; in small letters only a clear code does.
    known = [code.upper() for code in near if {code, code.upper()} & (CLEAR_CODES | {code} & CODES)]
    # First real one.
    return next(iter(known), None)
