"""Module: financing / RFQ emails to banks.
Treasury sees and may change each bank's RFQ email on screen and presses send; only then is it
queued through the outbound email engine. One RFQ goes to each bank on the allocation (the bank
that will issue that tranche's LC). Nothing is sent without this user command.
Scope: SOW step 4, BRD S4-W03, S4-A03, S4-M01; defaults Q-S4-A03-1, Q-S4-A04-1, Q-S4-A06-2, Q-S4-M01-1,
       Q-S4-W03-1, D17
"""

from dataclasses import replace

from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.financing.allocation import bank_of
from apps.financing.models import BankAllocation
from apps.financing.quote_links import with_reference
from apps.financing.records import open_request, refresh_status
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.masters.models import Bank
from apps.masters.rfq_templates import missing_wording
from apps.trades.models import Trade

# Longest body accepted, in characters.
MAX_BODY = 20_000
# Longest subject accepted, in characters.
MAX_SUBJECT = 500


def missing_setup(bank: Bank) -> str:
    """Purpose:  Say what must be set up before an RFQ can go to a bank.
    Inputs:   bank - the bank.
    Output:   the plain sentence, or "" when everything is there.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M01-1 (no RFQ without a contact address and an RFQ text)
    """
    # Contact address in the Bank Master.
    if not bank.rfq_email:
        # Plain sentence.
        return f"Add the RFQ contact address for {bank.name} in the Bank Master first."
    # The bank's own RFQ wording, or the shared one.
    gaps = missing_wording(bank)
    # Name each part, for example "the RFQ subject and the RFQ text".
    return (
        f"Write {' and '.join(gaps)} in the email templates first, for all banks or for {bank.name}."
        if gaps
        else ""
    )


def recipients(email: dict, bank: Bank) -> tuple[str, ...]:
    """Purpose:  Check the addresses of an RFQ draft.
    Inputs:   email - the EmailDraft as sent; bank - the bank it is for.
    Output:   the To addresses followed by the Cc addresses, all checked.
    Errors:   ValidationFailed for a bad address, or a To address that is not the bank's contact.
    Security: OWASP A03 (no header injection); trade data goes only to the bank's address in
              the Bank Master, with copies to the addresses the user saw.
    Scope:    BRD S4-A03, D17
    """
    # Checked To list.
    to = outbound.addresses(str(email.get("to", "")))
    # The RFQ goes to the bank's own contact address.
    if {address.lower() for address in to} != {bank.rfq_email.lower()}:
        # Plain message.
        raise ValidationFailed(
            code="RFQ_TO_INVALID", message="Send the RFQ to the bank's contact address in the Bank Master."
        )
    # Copies, checked when given.
    cc = str(email.get("cc") or "")
    # Both lists; the mail engine has no separate copy line.
    listed = to + (outbound.addresses(cc) if cc.strip() else ())
    # Only the bank and the company.
    outbound.bank_and_company_only(listed, bank.rfq_email)
    # Checked list.
    return listed


def text_of(email: dict, key: str, limit: int) -> str:
    """Purpose:  A required text part of an RFQ draft.
    Inputs:   email - the EmailDraft; key - "subject" or "body"; limit - longest length.
    Output:   the text.
    Errors:   ValidationFailed when it is missing, not text or too long.
    Security: OWASP A03 - type and size checked.
    Scope:    BRD S4-A03
    """
    # Value as sent.
    value = email.get(key)
    # Text with content, within the limit.
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        # Plain message.
        raise ValidationFailed(code="RFQ_TEXT_INVALID", message=f"Check the RFQ {key}.")
    # The text as the user saw it.
    return value


def draft_of(body: dict, bank: Bank, trade: Trade) -> outbound.Draft:
    """Purpose:  The email to queue, as the user saw and changed it.
    Inputs:   body - the command body with "email"; bank - the bank; trade - the trade.
    Output:   the draft.
    Errors:   ValidationFailed for a bad draft or an attachment (RFQs carry none).
    Security: OWASP A03 - every part checked.
    Scope:    BRD S4-A03; D17
    """
    # The EmailDraft.
    email = body.get("email")
    # A draft object with no files.
    if not isinstance(email, dict) or email.get("attachments"):
        # Plain message.
        raise ValidationFailed(code="RFQ_DRAFT_INVALID", message="The RFQ email must have no attachments.")
    # Checked parts.
    return outbound.Draft(
        purpose=OutboundEmail.Purpose.RFQ,
        to=recipients(email, bank),
        subject=text_of(email, "subject", MAX_SUBJECT),
        body=text_of(email, "body", MAX_BODY),
        trade=trade,
    )


def rfq_line(trade: Trade, bank: Bank, body: dict) -> BankAllocation:
    """Purpose:  The allocation line an RFQ is for: the bank on the open allocation, with a quantity.
    Inputs:   trade - the trade; bank - the bank; body - the command, see open_request.
    Output:   the line.
    Errors:   InvalidTransition when the bank has no quantity or is not set up for RFQs.
    Security: OWASP A04.
    Scope:    BRD S4-A03; defaults Q-S4-A03-1, Q-S4-M01-1
    """
    # Open request.
    request = open_request(trade, body)
    # The bank's active line with a quantity.
    line = BankAllocation.objects.filter(request=request, bank=bank, active=True, allocated_mt__gt=0).first()
    # One RFQ per bank on the allocation.
    if line is None:
        # 409.
        refuse(f"Enter a quantity for {bank.name} before sending its RFQ.", code="RFQ_NO_QUANTITY")
    # Contact address and template.
    gap = missing_setup(bank)
    # Say what is missing.
    if gap:
        # 409.
        refuse(gap, code="RFQ_SETUP_MISSING")
    # The line.
    return line


def send_rfq(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command sendRfq: queue the RFQ email the user saw, for one bank on the allocation.
    Inputs:   trade; body {"bank", "email": EmailDraft}; user - who pressed send.
    Output:   audit sentence.
    Errors:   InvalidTransition; NotFound; ValidationFailed (bad address or draft; nothing queued).
    Security: OWASP A03; nothing leaves Emami unless a user pressed send (D17).
    Scope:    BRD S4-W03, S4-A03, S4-A08
    """
    # Checked bank and its line.
    bank = bank_of(body)
    # Line on the open allocation.
    line = rfq_line(trade, bank, body)
    # Draft checked before anything is stored.
    draft = draft_of(body, bank, trade)
    # The server adds the reference the bank's reply is matched by.
    draft = replace(draft, subject=with_reference(draft.subject, line))
    # Queued; the send job records the outcome. The quantity asked for marks a later change of the split.
    line.rfq_email, line.rfq_mt, line.rfq_conversation_id = outbound.queue(draft, user), line.allocated_mt, ""
    # Save these columns.
    line.save(update_fields=["rfq_email", "rfq_mt", "rfq_conversation_id", "updated_at"])
    # Request status follows.
    refresh_status(line.request)
    # Audit sentence.
    return f"Sent RFQ to {bank.name} ({', '.join(draft.to)})"


def note_conversation(email: OutboundEmail, conversation: str) -> None:
    """Purpose:  Keep the conversation id of a sent RFQ, so its reply is matched by thread.
    Inputs:   email - the RFQ email; conversation - the id the mail client gave, or "".
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A04; default Q-S4-A04-1
    """
    # The line this RFQ is still the newest for.
    BankAllocation.objects.filter(rfq_email=email).update(rfq_conversation_id=conversation[:255])
