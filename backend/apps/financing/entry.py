"""Module: financing / typing or correcting a funding quote by hand.
Scope: decision D34; BRD S4-A06, S4-D03, S4-D04
"""

from django.utils import timezone

from apps.core.audit import Change, record_action
from apps.core.engines.commands import refuse
from apps.core.errors import NotFound, ValidationFailed
from apps.core.values import iso_day
from apps.financing.goahead import quote_of
from apps.financing.models import FundingQuote
from apps.financing.parts import PARTS, shown, typed_parts
from apps.mailbox.files import FILE_ID, attachment_trade, file_kind
from apps.mailbox.models import Attachment, DocumentKind
from apps.plan import hooks
from apps.plan.lines import is_cad, line_named, must_be_unlocked
from apps.plan.models import LCLine
from apps.trades.models import Trade
from apps.trades.values import single_date

# Longest funding code.
CODE_MAX = 80


def open_line(trade: Trade, body: dict) -> LCLine:
    """Purpose:  The line whose quote a command changes.
    Inputs:   trade - the trade; body - line (id).
    Output:   the line.
    Errors:   NotFound; InvalidTransition when locked, CAD, or finance gave the go-ahead.
    Security: OWASP A01 - only lines of this trade.
    Scope:    decision D34
    """
    # The line.
    line = line_named(body["line"], trade)
    # Not at the bank yet.
    must_be_unlocked(line)
    # No LC, no quote.
    if is_cad(line):
        # Plain message.
        refuse(f"{line} is CAD. It needs no funding quote.", code="GO_AHEAD_CAD")
    # Finance decided on these values.
    if getattr(quote_of(line), "go_ahead_at", None):
        # Plain message.
        refuse(
            "Finance gave the go-ahead for this quote. Take it back to change the quote.",
            code="GO_AHEAD_GIVEN",
        )
    # Free to change.
    return line


def validity_of(body: dict, quote: FundingQuote):
    """Purpose:  Read the last day of a typed quote.
    Inputs:   body - with or without validUntil; quote - as it is.
    Output:   the day; as before when it was not sent, None for no end.
    Errors:   ValidationFailed when it is not a date.
    Security: none.
    Scope:    decisions D34, D41, D42
    """
    # Not sent.
    if "validUntil" not in body:
        # As it is.
        return quote.valid_until
    # No end.
    if not body["validUntil"]:
        # Allowed (D43).
        return None
    # As a date.
    day = single_date(str(body["validUntil"])[:40])
    # Not a date.
    if day is None:
        # Plain message.
        raise ValidationFailed(
            code="QUOTE_VALIDITY", message="Enter until when the quote is valid, as a date."
        )
    # The day.
    return day


def shown_day(day) -> str:
    """Purpose:  A date as text for the history.
    Inputs:   day - a date, or None.
    Output:   ISO date, or an empty text.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Empty for None.
    return iso_day(day) or ""


def code_of(body: dict, quote: FundingQuote) -> str:
    """Purpose:  The funding code of a typed quote.
    Inputs:   body - the command; quote - the stored quote.
    Output:   the typed code, or the stored one when the command has none.
    Errors:   none.
    Security: OWASP A03 - a text of a limited length.
    Scope:    decision D34
    """
    # Sent or stored.
    return str(body.get("fundingCode", quote.funding_code) or "").strip()[:CODE_MAX]


def differences(quote: FundingQuote, parts: dict, valid_until) -> list[tuple[str, str, str, str]]:
    """Purpose:  What a typed quote changes.
    Inputs:   quote - the stored quote; parts, valid_until - the new values.
    Output:   (key, name, old text, new text) of each change.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A06
    """
    # Each part, before and after.
    rows = [(key, name, shown(quote.parts.get(key)), shown(parts.get(key))) for key, name in PARTS.items()]
    # The last day.
    rows.append(("valid_until", "Valid until", shown_day(quote.valid_until), shown_day(valid_until)))
    # Only what differs.
    return [row for row in rows if row[2] != row[3]]


def confirm_checks(quote: FundingQuote, body: dict, is_new_day: bool) -> None:
    """Purpose:  Take over what a user has checked besides the parts.
    Inputs:   quote; body - with checked; is_new_day - the user typed another last day.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D41
    """
    # Keys the user confirmed.
    checked = body.get("checked") if isinstance(body.get("checked"), list) else []
    # The last day.
    if is_new_day or "validUntil" in checked:
        # Sure now.
        quote.valid_confidence = 100
    # What did not fit the line.
    if "match" in checked:
        # Looked at.
        quote.doubts = []


def fill_quote(quote: FundingQuote, body: dict, user) -> list[tuple[str, str, str, str]]:
    """Purpose:  Put typed values on a quote and save it.
    Inputs:   quote; body - of saveQuote; user.
    Output:   (key, name, old, new) of each change.
    Errors:   ValidationFailed.
    Security: none.
    Scope:    decisions D34, D41
    """
    # Checked values.
    parts, valid_until = typed_parts(body["parts"], quote.parts), validity_of(body, quote)
    # What changes.
    changes = differences(quote, parts, valid_until)
    # First read values, to count the corrections.
    quote.edits = {key: old for key, _name, old, _new in changes if quote.extraction_id} | quote.edits
    # Checks of the last day and of the match.
    confirm_checks(quote, body, quote.valid_until != valid_until)
    # New values.
    quote.parts, quote.valid_until, quote.entered_by = parts, valid_until, user
    # The code; a later email is settled now.
    quote.funding_code, quote.newer_email = code_of(body, quote), None
    # Other values than in the final email need a go-ahead on the screen.
    quote.final_by = None if changes else quote.final_by
    # Stored.
    quote.save()
    # For the history.
    return changes


def save_quote(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command saveQuote: type, check or correct the funding quote of a line.
    Inputs:   trade; body - {line, parts, validUntil?, fundingCode?, checked?}; user - of finance.
    Output:   sentence for the history.
    Errors:   ValidationFailed; InvalidTransition when the line is locked, CAD or released.
    Security: none.
    Scope:    decisions D34, D41; BRD S4-A06
    """
    # The line.
    line = open_line(trade, body)
    # Its quote or a new one.
    quote = quote_of(line) or FundingQuote(
        line=line, received_at=timezone.now(), source=FundingQuote.Source.HAND
    )
    # Saved.
    changes = fill_quote(quote, body, user)
    # History with old and new value.
    for _key, name, old, new in changes:
        # One row each.
        record_action(
            user, "QUOTE_CHANGED", line, Change(f"{line}: changed {name}", f"Quote: {name}", old, new)
        )
    # A checked final email is the go-ahead.
    hooks.run_settled(line_named(line.pk, trade), user)
    # For the history.
    return f"Saved the funding quote of {line}"


def file_number(file_id: str) -> int:
    """Purpose:  The key of a stored file.
    Inputs:   file_id - for example "att-12".
    Output:   the number, or 0 for any other text.
    Errors:   none.
    Security: OWASP A03 - the fixed form only.
    Scope:    BRD S4-D04
    """
    # Prefix and number.
    match = FILE_ID.match(file_id)
    # Stored files only.
    return int(match.group(2)) if match and match.group(1) == "att" else 0


def statement_file(trade: Trade, file_id: str) -> Attachment:
    """Purpose:  The stored file a user attaches as cost statement.
    Inputs:   trade - the trade; file_id - "att-<pk>".
    Output:   the file.
    Errors:   NotFound for any other file.
    Security: OWASP A01 - only a quote or cost statement of this trade.
    Scope:    BRD S4-D04
    """
    # The file.
    item = Attachment.objects.select_related("email").filter(pk=file_number(file_id)).first()
    # Not there, of another trade, or no file of a bank quote.
    if item is None or attachment_trade(item) != trade.pk or file_kind(item) != DocumentKind.BANK_QUOTE:
        # The same answer for all.
        raise NotFound(code="FILE_NOT_FOUND", message="This trade has no such cost statement.")
    # The file.
    return item


def set_cost_statement(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command setCostStatement: attach a bank's cost statement to a quote, or take it off.
    Inputs:   trade - the trade; body - line and fileId (None takes it off); _user - unused.
    Output:   audit sentence.
    Errors:   NotFound when the line has no quote or the file does not belong here.
    Security: see statement_file.
    Scope:    BRD S4-D04
    """
    # The line and its quote.
    line = line_named(body["line"], trade)
    # No quote yet.
    if quote_of(line) is None:
        # Plain message.
        raise NotFound(code="QUOTE_NOT_FOUND", message="This LC line has no funding quote yet.")
    # The file, or none.
    line.quote.cost_statement = statement_file(trade, str(body["fileId"])) if body["fileId"] else None
    # Saved.
    line.quote.save(update_fields=["cost_statement", "updated_at"])
    # Attached or taken off.
    done = "Attached the cost statement to" if line.quote.cost_statement else "Took the cost statement off"
    # For the trade's history.
    return f"{done} the quote of {line}"
