"""Module: tests / security review fixes.
Costs hidden from users without the financing view; bank replies only from the bank's domain and
never over Treasury's own values; no admin changes their own roles; bank emails copy only the bank
and the company. Values are made up.
Scope: defaults Q-S6-A06-1; BRD S4-A04, S4-W03, S5-W09; admin users screen
"""

# ruff: noqa: F811 - the Step 4 fixtures are imported and then used by name, as pytest does.

import pytest

from apps.core.roles import Role
from apps.financing.models import BankQuote
from apps.financing.quotes import on_bank_quote
from apps.mailbox import outbound
from apps.mailbox.models import DocumentKind, InboundEmail
from tests.helpers import client_for
from tests.test_step_4 import act, at_step_4, financing, reply, world  # noqa: F401 - fixtures used by name


def test_costs_hidden_without_financing_view(at_step_4):
    """A Trade user sees the quote without funding code or costs; Treasury sees them."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation and its reply.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Read reply.
    on_bank_quote(reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1"}))
    # Treasury sees the code.
    assert financing(at_step_4["a"], trade)["quotes"][str(bank.pk)]["fundingCode"] == "FC-1"
    # Trade user does not.
    assert financing(at_step_4["trade_user"], trade)["quotes"][str(bank.pk)]["fundingCode"] is None


def test_quote_mails_hidden_without_financing_view(at_step_4):
    """Bank quote emails are left out of the mail list for a Trade user."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation and its reply.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Read reply.
    on_bank_quote(reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1"}))
    # Classified as a bank quote, as intake does.
    InboundEmail.objects.update(kind=DocumentKind.BANK_QUOTE)
    # Steps of the mails each user sees.
    steps_of = [
        [row["step"] for row in c.get("/api/mails").json()] for c in (at_step_4["a"], at_step_4["trade_user"])
    ]
    # Treasury sees the quote; the Trade user does not.
    assert 4 in steps_of[0] and 4 not in steps_of[1]


def test_reply_from_outside_the_bank_is_not_applied(at_step_4):
    """A reply with the right reference from another domain changes nothing."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Reply with the reference.
    reading = reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "EVIL"})
    # Sent from outside the bank.
    reading.email.sender = "someone@outside.example"
    # Saved.
    reading.email.save(update_fields=["sender"])
    # Not matched, nothing stored.
    assert on_bank_quote(reading) is None and not BankQuote.objects.exists()


def test_reply_never_replaces_edited_quote(at_step_4):
    """A newer reply leaves a quote that Treasury corrected as it is."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation and its first reply.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # First reply.
    on_bank_quote(reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1"}))
    # Treasury corrects it.
    act(
        at_step_4["a"],
        trade,
        {"type": "editQuote", "bank": str(bank.pk), "key": "fundingCode", "value": "FC-9"},
    )
    # Second reply.
    on_bank_quote(reply(f"RE: RFQ-{trade.pk}-{bank.pk} again", {"funding_code": "FC-2"}))
    # The correction stays.
    assert BankQuote.objects.get().funding_code == "FC-9"


def test_admin_cannot_change_own_roles(make_user):
    """A Finance admin cannot give themselves more roles; switching off stays refused too."""
    # Finance user is an admin of masters and users.
    me = make_user(Role.FINANCE)
    # A company address.
    me.email = "test.admin@emamiagrotech.com"
    # Saved.
    me.save(update_fields=["email"])
    # Own account with more roles.
    body = {"name": "Test Admin", "email": me.email, "role": "Finance, Trade", "active": True}
    # Refused.
    assert client_for(me).put(f"/api/users/{me.pk}", body, format="json").status_code == 409


def test_bank_email_copies_only_bank_and_company(settings):
    """A copy to a private address is refused; the bank and the company domain are allowed."""
    # Company domain.
    settings.COMPANY_MAIL_DOMAIN = "company.example"
    # Allowed.
    outbound.bank_and_company_only(("rfq@bank.example", "desk@company.example"), "rfq@bank.example")
    # Refused, naming the address.
    with pytest.raises(outbound.ValidationFailed) as caught:
        # Private copy.
        outbound.bank_and_company_only(("rfq@bank.example", "me@private.example"), "rfq@bank.example")
    # The message names it.
    assert "me@private.example" in caught.value.message
