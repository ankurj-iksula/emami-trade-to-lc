"""Module: financing / a bank's confirmation cost statement.
A statement that comes outside the bank's reply is uploaded by hand for the trade, then attached to
that bank's line, where it is shown with the quote. Its values are typed into the quote fields; the
system never makes a statement itself.
Scope: SOW step 4, BRD S4-D04; default Q-S4-D04-1
"""

from apps.core.errors import NotFound
from apps.financing.models import BankAllocation
from apps.financing.quote_edit import quote_line
from apps.mailbox.files import FILE_ID, attachment_trade, file_kind
from apps.mailbox.models import Attachment, DocumentKind
from apps.trades.models import Trade


def set_cost_statement(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command setCostStatement: attach a stored file to a bank's quote, or take it off.
    Inputs:   trade; body {"bank", "fileId" ("att-<id>", or null to take it off), "request" with
              several vessels}; _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition when locked or Step 4 is closed; NotFound; ValidationFailed.
    Security: OWASP A01 role checked by the engine; A04 - nothing changes after submission.
    Scope:    BRD S4-D04; default Q-S4-D04-1
    """
    # The bank's open line.
    line = quote_line(trade, body)
    # The file, or none.
    line.cost_statement = statement_file(trade, str(body["fileId"])) if body["fileId"] else None
    # Save one column.
    line.save(update_fields=["cost_statement", "updated_at"])
    # The trade's history is open to every role: no file name and no cost.
    done = "Attached the cost statement to" if line.cost_statement else "Took the cost statement off"
    # Audit sentence.
    return f"{done} {line.bank.name}'s quote"


def statement_file(trade: Trade, file_id: str) -> Attachment:
    """Purpose:  The stored file a setCostStatement command names.
    Inputs:   trade - the trade; file_id - "att-<id>".
    Output:   the file.
    Errors:   NotFound for a bad id, a file of another trade, or a file that is not from a bank.
    Security: OWASP A01 - only this trade's files; only kinds that other roles cannot open, so costs
              never sit in an open file.
    Scope:    default Q-S4-D04-1
    """
    # Form first.
    match = FILE_ID.match(file_id)
    # A file of this trade, sent by a bank or uploaded as its statement.
    found = match and match.group(1) == "att" and bank_file(trade, int(match.group(2)))
    # Anything else.
    if not found:
        # Same answer as a missing file.
        raise NotFound(code="FILE_NOT_FOUND", message="The file was not found.")
    # The file.
    return found


def bank_file(trade: Trade, pk: int) -> Attachment | None:
    """Purpose:  Find a file of a trade that came from a bank.
    Inputs:   trade - the trade; pk - the file's number.
    Output:   the file, or None.
    Errors:   none.
    Security: OWASP A01 - see statement_file.
    Scope:    default Q-S4-D04-1
    """
    # The file with its email.
    item = Attachment.objects.select_related("email").filter(pk=pk).first()
    # Not stored, or of another trade.
    if item is None or attachment_trade(item) != trade.pk:
        # None.
        return None
    # A bank's reply or statement only.
    return item if file_kind(item) == DocumentKind.BANK_QUOTE else None


def statement_view(line: BankAllocation) -> dict | None:
    """Purpose:  A bank's cost statement for the screen.
    Inputs:   line - the bank line with its statement joined.
    Output:   {"fileId", "name"}, or None.
    Errors:   none.
    Security: the storage path is never sent.
    Scope:    BRD S4-D04
    """
    # The file, if any.
    item = line.cost_statement
    # Opens at /api/files/{fileId}.
    return {"fileId": f"att-{item.pk}", "name": item.filename} if item else None
