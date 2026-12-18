"""Module: financing / reading a funding quote from an email.
An email can hold several LCs, and a thread with older emails below the newest one. The newest rates count.
When they name no LC, they are for every LC named in the same email or in the one below it.
Scope: decisions D34, D43; BRD S4-A04
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from itertools import pairwise

from apps.financing.parts import new_part
from apps.financing.quote_labels import PART_KEYS, groups_of, named_by, row_of, rows_of
from apps.mailbox.outbound import domain_of
from apps.plan.cells import NONE, SURE, date_text
from apps.plan.names import bank_at
from apps.trades.values import single_date

# Where the rate starts in "bank, rate".
RATE = re.compile(r"(?:\b(?:SOFR|EURIBOR|SONIA|LIBOR|TERM\s+SOFR|NIL)\b|\d).*$", re.IGNORECASE)
# What stands between the bank and the rate.
BETWEEN = re.compile(r"(?:[\s,;:@|\u2013\u2014-]|\bat\b)+$", re.IGNORECASE)
# A line number of the system.
LINE_NAME = re.compile(r"\bLC-(\d{1,12})\b", re.IGNORECASE)
# The start of an older email in a thread, with the address of its sender when it is written.
OLDER = re.compile(
    r"^[\s>*]*(?:From:\s*(?P<sender>.*)|On\b.{5,200}\bwrote:\s*)$", re.IGNORECASE | re.MULTILINE
)
# An email address.
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Words that name an end of the quote in a sentence.
ENDS = re.compile(r"\bvalid(?:ity)?\b|\bexpir(?:y|es|ing)\b|\bfirm\s+(?:until|till|for)\b", re.IGNORECASE)
# Field of the document reader for each label.
READ_AS = {"line": "lc_line", "bank": "lc_bank", "qty": "quantity_mt", "valid": "valid_until"}
# Confidence of a labelled value and of a part without its bank.
LABELLED, HALF = 95, 40


@dataclass
class Block:
    """The quote of one LC as it is written."""

    # Number of the LC line, when it is named.
    line_id: int | None = None
    # What names the LC: texts by key, see quote_labels.IDENTITY.
    named: dict[str, str] = field(default_factory=dict)
    # Parts by key, see parts.new_part.
    parts: dict = field(default_factory=dict)
    # Last day, or None.
    valid_until: object = None
    # How sure the last day is; no day at all is fine (D43), an unclear one is not.
    valid_confidence: int = SURE
    # Funding code.
    code: str = ""
    # The rates are not in the text of the sender, but in an older email below it.
    is_below: bool = False


def part_from(text: str, bank: str = "", confidence: int = LABELLED) -> dict | None:
    """Purpose:  Read "bank, rate".
    Inputs:   text; bank - used when the text names none; confidence - of a complete part.
    Output:   the part, or None without a rate; without a bank it has a low confidence.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # The rate.
    found = RATE.search(text)
    # None.
    if found is None:
        # Not quoted.
        return None
    # The bank in front of it.
    name = BETWEEN.sub("", text[: found.start()]).strip() or bank
    # The part.
    return new_part(name, found.group(0).strip(), confidence if name else HALF)


def parts_in(group: dict[str, str], bank: str = "") -> dict:
    """Purpose:  The rates of a group.
    Inputs:   group - value by key; bank - used for a part without a bank.
    Output:   parts by key.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Each label.
    parts = {key: part_from(group.get(key, ""), bank) for key in PART_KEYS}
    # With a rate.
    return {key: part for key, part in parts.items() if part}


def sender_in(header: re.Match) -> str:
    """Purpose:  The address in the header of an older email.
    Inputs:   header - match of OLDER.
    Output:   the address, or "".
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # After "From:", when it is written.
    found = ADDRESS.search(header.group("sender") or "")
    # Address or nothing.
    return found.group(0) if found else ""


def emails_in(text: str, sender: str) -> list[tuple[str, str]]:
    """Purpose:  Split a thread into its emails.
    Inputs:   text; sender - of the newest one.
    Output:   (text, address of the sender), newest first.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Where older ones start.
    headers = list(OLDER.finditer(text))
    # The start of each email, with the newest one first, and the end.
    places = [0, *(header.start() for header in headers), len(text)]
    # Text of each.
    texts = [text[start:end] for start, end in pairwise(places)]
    # With its sender.
    return list(zip(texts, [sender, *map(sender_in, headers)], strict=True))


def end_of(group: dict[str, str], text: str) -> tuple[object, int]:
    """Purpose:  Read until when a quote is valid.
    Inputs:   group - value by key; text - the whole email.
    Output:   (day or None, confidence); 0 when an end is written but not clear, so that a person looks at
              it.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # A labelled day.
    if group.get("valid"):
        # As a date.
        cell = date_text(group["valid"])
        # Day and how sure it is.
        return single_date(group["valid"]), cell.confidence
    # An end in a sentence.
    is_named = any(ENDS.search(line) for line in text.splitlines() if row_of(line) is None)
    # Unclear, or no end at all.
    return None, NONE if is_named else SURE


def block_of(group: dict[str, str], text: str = "", bank: str = "") -> Block:
    """Purpose:  Turn one group of labelled values into a block.
    Inputs:   group; text - the whole email; bank - of its sender.
    Output:   the block.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # The number of the line.
    number = LINE_NAME.search(group.get("line", ""))
    # Last day.
    day, confidence = end_of(group, text)
    # All values.
    return Block(
        line_id=int(number.group(1)) if number else None,
        named={key: group[key] for key in named_by(group)},
        parts=parts_in(group, bank),
        valid_until=day,
        valid_confidence=confidence,
        code=group.get("code", "")[:80],
    )


def only_names(group: dict[str, str]) -> dict[str, str]:
    """Purpose:  The part of a group that says which LC it is for.
    Inputs:   group - value by key.
    Output:   value by key, without the rates.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Names only.
    return {key: group[key] for key in named_by(group)}


def names_below(emails: list[list[dict]]) -> list[Block]:
    """Purpose:  The LCs named in the first email of a thread that names any.
    Inputs:   emails - groups of each email, newest first.
    Output:   one block without rates for each LC.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Groups with a name, by email.
    named = [list(filter(named_by, email)) for email in emails]
    # The first email that has any, without its rates.
    return [block_of(only_names(group)) for group in next(filter(None, named), [])]


def for_each_lc(block: Block, emails: list[list[dict]]) -> list[Block]:
    """Purpose:  Give rates that name no LC to every LC named with them.
    Inputs:   block - the rates; emails - groups of this email and of the older ones.
    Output:   one block for each LC, see names_below; the block itself when none is named.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # The same rates for each.
    return [replace(block, line_id=item.line_id, named=item.named) for item in names_below(emails)] or [block]


def first_of_each(blocks: list[Block]) -> list[Block]:
    """Purpose:  Leave out an older copy of the same line.
    Inputs:   blocks - in the order of the text.
    Output:   the first block of each line number, and every block without one.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # By line.
    seen = {}
    # In order.
    for place, block in enumerate(blocks):
        # The first one stays.
        seen.setdefault(block.line_id or f"block {place}", block)
    # Without copies.
    return list(seen.values())


def bank_of(sender: str) -> str:
    """Purpose:  The bank that sent an email.
    Inputs:   sender - its address.
    Output:   its name in the Bank Master, or "".
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # By its domain.
    return str(bank_at(sender) or "") if domain_of(sender) else ""


def blocks_in(groups: list[dict], text: str, sender: str) -> list[Block]:
    """Purpose:  The quotes of one email.
    Inputs:   groups - its labelled values; text - the email; sender - its address.
    Output:   one block for each group with a rate.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # The bank that wrote it.
    bank = bank_of(sender)
    # Each group.
    return [block_of(group, text, bank) for group in groups if parts_in(group)]


def spread(blocks: list[Block], emails: list[list[dict]]) -> list[Block]:
    """Purpose:  Bring the quotes of an email to their LCs.
    Inputs:   blocks - quotes of one email; emails - groups of it and of the older ones.
    Output:   one block for each LC.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # One quote that names no LC is for all of them.
    is_shared = len(blocks) == 1 and not blocks[0].named
    # Rates for all LCs, or a quote for each.
    return for_each_lc(blocks[0], emails) if is_shared else first_of_each(blocks)


def read_blocks(text: str, sender: str = "") -> list[Block]:
    """Purpose:  Read every quote in an email.
    Inputs:   text - its body, with the older emails below; sender - of the newest one.
    Output:   one block for each LC, from the newest email that has rates.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Emails of the thread.
    emails = emails_in(text, sender)
    # Labelled values of each.
    groups = [groups_of(rows_of(part)) for part, _sender in emails]
    # From the newest one down.
    for place, email in enumerate(emails):
        # Its quotes.
        blocks = blocks_in(groups[place], *email)
        # The first email that has any.
        if blocks:
            # Older ones do not count; a quote of somebody else is marked.
            return [replace(block, is_below=place > 0) for block in spread(blocks, groups[place:])]
    # No quote.
    return []


def read_part(fields: dict, key: str) -> dict:
    """Purpose:  Make one part from the fields the AI read.
    Inputs:   fields - (text, confidence 0 to 1) by field key; key - of the part.
    Output:   the part; as sure as its weakest field.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Rate and bank.
    (rate, sure), (bank, known) = fields[f"{key}_rate"], fields.get(f"{key}_bank", ("", 0))
    # The part.
    return new_part(bank, rate, round(100 * min(sure, known)))


def read_day(block: Block, fields: dict) -> None:
    """Purpose:  Take over how sure the AI was about the last day.
    Inputs:   block; fields - (text, confidence 0 to 1) by field key.
    Output:   none; changed in place.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Confidence of the field.
    _text, sure = fields.get("valid_until", ("", 1))
    # Not surer than the reading.
    if block.valid_until:
        # The weaker one.
        block.valid_confidence = min(block.valid_confidence, round(100 * sure))


def parts_read(fields: dict, values: dict[str, str]) -> dict:
    """Purpose:  The rates the AI read.
    Inputs:   fields - (text, confidence 0 to 1) by field key; values - text by key, "" when missing.
    Output:   part by key, only with a rate.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Each part with a rate.
    return {key: read_part(fields, key) for key in PART_KEYS if values[f"{key}_rate"]}


def from_reading(fields: dict) -> Block | None:
    """Purpose:  Make a block from the fields the AI read.
    Inputs:   fields - (text, confidence 0 to 1) by field key.
    Output:   the block, or None without a rate.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D41, D43
    """
    # Texts only.
    values = defaultdict(str, zip(fields, (value for value, _confidence in fields.values()), strict=True))
    # As labelled values.
    block = block_of({key: values[name] for key, name in READ_AS.items()})
    # Filled rates.
    block.parts = parts_read(fields, values)
    # The code.
    block.code = values["funding_code"][:80]
    # The last day.
    read_day(block, fields)
    # Only with a rate.
    return block if block.parts else None
