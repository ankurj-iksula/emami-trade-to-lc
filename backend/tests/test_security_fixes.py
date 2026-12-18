"""Module: tests / security review fixes.
No admin changes their own roles; bank emails copy only the bank and the company. Who sees quotes and
which sender may bring one is in test_funding_quote. Values are made up.
Scope: defaults Q-S6-A06-1; BRD S4-A04, S4-W03, S5-W09; admin users screen
"""

import pytest

from apps.core.roles import Role
from apps.mailbox import outbound
from tests.helpers import client_for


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
