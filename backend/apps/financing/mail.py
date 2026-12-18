"""Module: financing / checking the email to a bank that finance saw and maybe changed.
Scope: decision D35; BRD S4-W03
"""

import re

from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.masters.models import Bank
from apps.masters.rfq_templates import missing_wording
from apps.trades.models import Trade

# Longest body and subject.
MAX_BODY, MAX_SUBJECT = 20_000, 500
# The name of a field in a template, for example {lines}.
FIELD = re.compile(r"\{[a-z_]+\}")


def setup_gap(bank: Bank) -> str:
    """Purpose:  Say what must be set up before a bank can be asked.
    Inputs:   bank - the bank.
    Output:   a sentence, or an empty text when nothing is missing.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W03
    """
    # No address.
    if not bank.rfq_email:
        # Bank Master.
        return f"Add the email address of {bank.name} in the Bank Master first."
    # Parts of the template without a text.
    gaps = " and ".join(missing_wording(bank))
    # Template.
    return f"Write {gaps} in the email templates first." if gaps else ""


def recipients(email: dict, bank: Bank) -> tuple[str, ...]:
    """Purpose:  Check the addresses of the email.
    Inputs:   email - to and cc; bank - the bank.
    Output:   every address.
    Errors:   ValidationFailed when the bank's own address is not the only one in "to".
    Security: OWASP A01 - only the bank and the company get the email.
    Scope:    BRD S4-W03
    """
    # Checked addresses.
    to = outbound.addresses(str(email.get("to", "")))
    # The bank's address only.
    if {address.lower() for address in to} != {bank.rfq_email.lower()}:
        # Plain message.
        raise ValidationFailed(
            code="ASK_TO_INVALID", message="Send the request to the bank's address in the Bank Master."
        )
    # Optional copies.
    cc = str(email.get("cc") or "")
    # Together.
    listed = to + (outbound.addresses(cc) if cc.strip() else ())
    # No one outside the bank and the company.
    outbound.bank_and_company_only(listed, bank.rfq_email)
    # Checked.
    return listed


def text_of(email: dict, key: str, limit: int) -> str:
    """Purpose:  A required text of the email.
    Inputs:   email; key - subject or body; limit - most characters.
    Output:   the text.
    Errors:   ValidationFailed when it is missing, too long or still has a field name in it.
    Security: OWASP A03 - length is limited.
    Scope:    decision D35
    """
    # As sent.
    value = email.get(key)
    # Missing or too long.
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        # Plain message.
        raise ValidationFailed(code="ASK_TEXT_INVALID", message=f"Check the {key} of the email.")
    # A field that was not filled.
    left = FIELD.search(value)
    # Never sent like this.
    if left:
        # Its name.
        raise ValidationFailed(
            code="ASK_TEXT_INVALID", message=f"Replace {left.group(0)} in the {key} of the email."
        )
    # Fine.
    return value


def draft_of(email, bank: Bank, trade: Trade) -> outbound.Draft:
    """Purpose:  The email to queue, as finance saw it.
    Inputs:   email - to, cc, subject, body; bank - the bank; trade - the trade.
    Output:   the draft.
    Errors:   InvalidTransition when the setup is not complete; ValidationFailed.
    Security: see recipients; no attachments.
    Scope:    BRD S4-W03
    """
    # Setup of the bank.
    gap = setup_gap(bank)
    # Not complete.
    if gap:
        # Say what to do.
        refuse(gap, code="ASK_SETUP_MISSING")
    # An object without files.
    if not isinstance(email, dict) or email.get("attachments"):
        # Plain message.
        raise ValidationFailed(code="ASK_DRAFT_INVALID", message="The email must have no attachments.")
    # Checked parts.
    return outbound.Draft(
        purpose=OutboundEmail.Purpose.RFQ,
        to=recipients(email, bank),
        subject=text_of(email, "subject", MAX_SUBJECT),
        body=text_of(email, "body", MAX_BODY),
        trade=trade,
    )
