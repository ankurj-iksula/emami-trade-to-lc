"""Module: masters / value checks for master data saves.
Small parsers that check one screen value and turn it into the stored value. Each raises
ValidationFailed with a plain sentence naming the field. KEEP means "leave the stored value as is".
Scope: contract saveMaster -> PUT /api/masters/{kind}/{id}
"""

import re
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.core.errors import ValidationFailed

# Marker: the value is not stored (null on the screen for a field the table keeps as is).
KEEP = object()
# SWIFT / BIC code: 8 or 11 letters and digits.
SWIFT_RULE = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")
# Most lines kept in a clause list.
LINES_MAX = 50
# Most characters in one clause line.
LINE_CHARS = 1000


def is_text(value, limit: int) -> bool:
    """Purpose:  Say whether a value is text of at most `limit` characters.
    Inputs:   value - from the body; limit - most characters.
    Output:   True or False.
    Errors:   none.
    Security: OWASP A03 - type and size.
    Scope:    master data saves
    """
    # Text of the right size.
    return isinstance(value, str) and len(value) <= limit


def is_amount(value, high: float) -> bool:
    """Purpose:  Say whether a value is a number from 0 to `high` (true/false are not numbers).
    Inputs:   value - from the body; high - largest value.
    Output:   True or False.
    Errors:   none.
    Security: OWASP A03 - type and range.
    Scope:    master data saves
    """
    # Number, not a flag, in range.
    return not isinstance(value, bool) and isinstance(value, int | float) and 0 <= value <= high


def short_texts(items, most: int, chars: int) -> bool:
    """Purpose:  Say whether a value is a list of at most `most` texts of at most `chars` characters.
    Inputs:   items - from the body; most - most entries; chars - most characters per entry.
    Output:   True or False.
    Errors:   none.
    Security: OWASP A03 - type and size.
    Scope:    master data saves, admin lists
    """
    # A short list of short texts.
    return isinstance(items, list) and len(items) <= most and all(is_text(item, chars) for item in items)


def refuse(label: str, sentence: str) -> ValidationFailed:
    """Purpose:  Build the error for one bad value.
    Inputs:   label - field name the user sees; sentence - what is wrong.
    Output:   the error to raise.
    Errors:   none.
    Security: OWASP A10 - plain message, no internal names.
    Scope:    master data saves
    """
    # Typed error.
    return ValidationFailed(code="MASTER_INVALID", message=f"{label}: {sentence}")


def text(label: str, limit: int, required: bool = False):
    """Purpose:  Parser for a text value.
    Inputs:   label - field name; limit - most characters; required - must not be empty.
    Output:   parser(value) -> trimmed text.
    Errors:   the parser raises ValidationFailed for a non-text, too long or missing value.
    Security: OWASP A03 - type and size checked.
    Scope:    master data saves
    """

    def parse(value) -> str:
        """Purpose:  Check one text value.
        Inputs:   value - from the body.
        Output:   trimmed text ("" for null).
        Errors:   ValidationFailed.
        Security: OWASP A03.
        Scope:    master data saves
        """
        # Null is empty text.
        value = "" if value is None else value
        # Text of the right size, present when required.
        if not is_text(value, limit) or (required and not value.strip()):
            # Plain message.
            raise refuse(label, f"enter text of at most {limit} characters.")
        # Trimmed.
        return value.strip()

    # Required flag for the save loop.
    parse.required = required
    # Parser.
    return parse


def number(label: str, high: float, whole: bool = False):
    """Purpose:  Parser for an optional number from 0 to a limit.
    Inputs:   label - field name; high - largest value; whole - whole numbers only.
    Output:   parser(value) -> Decimal, int or None.
    Errors:   the parser raises ValidationFailed outside the range or for text.
    Security: OWASP A03 - type and range checked; booleans are not numbers.
    Scope:    master data saves
    """

    def parse(value):
        """Purpose:  Check one number.
        Inputs:   value - from the body.
        Output:   the number, or None for null.
        Errors:   ValidationFailed.
        Security: OWASP A03.
        Scope:    master data saves
        """
        # Null stays empty.
        if value is None:
            # Empty.
            return None
        # A number in range (whole when asked).
        if not is_amount(value, high):
            # Plain message.
            raise refuse(label, f"enter a number from 0 to {high:g}.")
        # Whole or decimal.
        return int(value) if whole else Decimal(str(value))

    # Never required.
    parse.required = False
    # Parser.
    return parse


def day(label: str):
    """Purpose:  Parser for an optional ISO date (YYYY-MM-DD).
    Inputs:   label - field name.
    Output:   parser(value) -> date or None.
    Errors:   the parser raises ValidationFailed for other text.
    Security: OWASP A03.
    Scope:    master data saves (vessel drydock and SIRE dates)
    """

    def parse(value):
        """Purpose:  Check one date.
        Inputs:   value - from the body.
        Output:   the date, or None for null or empty text.
        Errors:   ValidationFailed.
        Security: OWASP A03.
        Scope:    master data saves
        """
        # Empty stays empty.
        if value in (None, ""):
            # Empty.
            return None
        try:
            # ISO date only.
            return date.fromisoformat(str(value)[:10])
        except ValueError as error:  # failure path
            # Plain message.
            raise refuse(label, "enter a date as YYYY-MM-DD.") from error

    # Never required.
    parse.required = False
    # Parser.
    return parse


def choice(label: str, mapping: dict):
    """Purpose:  Parser for a value from a fixed list.
    Inputs:   label - field name; mapping - screen value -> stored value.
    Output:   parser(value) -> stored value, or KEEP for null.
    Errors:   the parser raises ValidationFailed for any other value.
    Security: OWASP A03 - fixed list only.
    Scope:    master data saves
    """

    def parse(value):
        """Purpose:  Check one listed value.
        Inputs:   value - from the body.
        Output:   the stored value, or KEEP for null.
        Errors:   ValidationFailed.
        Security: OWASP A03.
        Scope:    master data saves
        """
        # Null keeps the stored value.
        if value is None:
            # Keep.
            return KEEP
        # Listed values only.
        if not isinstance(value, str | bool) or value not in mapping:
            # Plain message.
            raise refuse(label, "choose a value from the list.")
        # Stored value.
        return mapping[value]

    # Never required.
    parse.required = False
    # Parser.
    return parse


def swift(value) -> str:
    """Purpose:  Check a SWIFT / BIC code.
    Inputs:   value - from the body.
    Output:   the code in capitals, or "" for empty.
    Errors:   ValidationFailed for any other form.
    Security: OWASP A03.
    Scope:    SOW step 5 (Bank Master, SWIFT code)
    """
    # Capitals without spaces.
    code = str(value or "").replace(" ", "").upper()
    # Empty, or 8 or 11 letters and digits.
    if code and not SWIFT_RULE.match(code):
        # Plain message.
        raise refuse("SWIFT code", "enter 8 or 11 letters and digits.")
    # Code.
    return code


def email(value) -> str:
    """Purpose:  Check the bank's RFQ address.
    Inputs:   value - from the body.
    Output:   the address, or "" for empty.
    Errors:   ValidationFailed for an address of the wrong form.
    Security: OWASP A03; RFQs go only to this stored address (no free recipients).
    Scope:    SOW step 4 (RFQ)
    """
    # Trimmed text.
    address = str(value or "").strip()
    try:
        # Django's address rule, when filled.
        if address:
            # Check.
            validate_email(address)
    except ValidationError as error:  # failure path
        # Plain message.
        raise refuse("Email", "enter a valid email address.") from error
    # Address.
    return address


def entry_lines(label: str):
    """Purpose:  Parser for a list of entries kept one per line, such as the 46A documents list.
    Inputs:   label - field name the user sees.
    Output:   parser(value) -> the entries joined by new lines.
    Errors:   the parser raises ValidationFailed for a non-list, a non-text entry, an entry over
              1000 characters or more than 50 entries.
    Security: OWASP A03 - type and size checked.
    Scope:    SOW step 5 (supplier 46A and 47A lists, Q-S5-A05-2)
    """

    def parse(value) -> str:
        """Purpose:  Check one list of entries.
        Inputs:   value - list of texts, or null for none.
        Output:   the trimmed entries, one per line, blank ones dropped.
        Errors:   ValidationFailed.
        Security: OWASP A03.
        Scope:    SOW step 5
        """
        # Null is no entries.
        items = value or []
        # A short list of short texts.
        if not short_texts(items, LINES_MAX, LINE_CHARS):
            # Plain message.
            raise refuse(label, f"enter at most {LINES_MAX} lines of at most {LINE_CHARS} characters.")
        # One entry per line, trimmed, blank ones dropped.
        return "\n".join(item.strip().replace("\n", " ") for item in items if item.strip())

    # Never required.
    parse.required = False
    # Parser.
    return parse


def millions(value):
    """Purpose:  Turn a limit in USD millions into US dollars.
    Inputs:   value - number of millions, or null.
    Output:   Decimal dollars, or None.
    Errors:   ValidationFailed outside 0 to 100,000 million.
    Security: OWASP A03.
    Scope:    Bank.limitM (kept for the master only)
    """
    # Checked number of millions.
    amount = number("LC limit", 100_000)(value)
    # Dollars.
    return None if amount is None else (amount * 1_000_000).quantize(Decimal("0.01"))
