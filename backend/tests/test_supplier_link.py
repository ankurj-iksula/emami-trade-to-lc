"""Module: tests / linking a seller to the supplier master.
The system links only an exact name; a user links any other seller with linkSupplier, also after the
steps are approved, and the audit log holds the old and the new record. Every value is made up.
Scope: BRD S6-F03, S6-M02; default Q-S6-M02-1
"""

import pytest

from apps.core.engines.commands import REGISTRY
from apps.core.models import AuditEntry
from apps.core.roles import CHANGE_RULES, Area, Role
from apps.masters.models import Bank, Supplier
from apps.trades.supplier_link import same_name
from tests.helpers import client_for
from tests.mis_helpers import contract_for, lc_for, trade_with


@pytest.fixture
def master(db):
    """One made-up supplier."""
    # Record.
    return Supplier.objects.create(name="Test Seller S.A.")


def link(client, trade, value):
    """Send the command linkSupplier."""
    # One POST.
    return client.post(
        f"/api/trades/{trade.pk}/actions", {"type": "linkSupplier", "supplier": value}, format="json"
    )


@pytest.mark.parametrize(
    ("name", "found"),
    [("TEST  seller, SA", True), ("Test Seller", False), ("Test Seller SA Geneva", False), ("", False)],
)
def test_only_the_exact_name_matches(master, name, found):
    """Case, spaces and punctuation do not matter; a shorter or longer name is not a match."""
    # Match.
    assert (same_name(name) == master) is found


def test_two_records_with_one_name_match_nothing(master):
    """When two records have the same name the system does not guess."""
    # The same name, written differently.
    Supplier.objects.create(name="TEST SELLER SA")
    # No match.
    assert same_name("Test Seller SA") is None


def test_link_works_after_approval_and_is_audited(master, api):
    """Both steps are confirmed; the link is stored with the old and new value, and the name stays."""
    # Approved trade with a seller written in full.
    trade = trade_with(seller_name="Test Seller Geneva")
    # Contract.
    contract_for(trade)
    # Linked.
    answer = link(api[0], trade, str(master.pk))
    # The trade shows the master record.
    assert answer.status_code == 200 and answer.json()["supplier"] == str(master.pk)
    # Corrected to another record.
    other = Supplier.objects.create(name="Other Seller")
    # Again.
    assert link(api[0], trade, str(other.pk)).status_code == 200
    # Audit rows, oldest first.
    rows = AuditEntry.objects.filter(field="Supplier in the master").order_by("pk")
    # Old and new value of each.
    assert list(rows.values_list("old_value", "new_value")) == [
        ("", "Test Seller S.A."),
        ("Test Seller S.A.", "Other Seller"),
    ]
    # The name in the documents is untouched.
    trade.refresh_from_db()
    # As written.
    assert trade.seller_name == "Test Seller Geneva"


def test_link_refusals(master, api, make_user):
    """An unknown or switched off record, the same record, and a user of another team are refused."""
    # Trade.
    trade = trade_with()
    # Switched off record.
    off = Supplier.objects.create(name="Old Seller", is_active=False)
    # Not in the list.
    for value in ("999", "abc", str(off.pk)):
        # Plain message.
        assert link(api[0], trade, value).json()["code"] == "SUPPLIER_UNKNOWN"
    # Other team.
    assert link(client_for(make_user(Role.TREASURY)), trade, str(master.pk)).status_code == 403
    # Linked once.
    link(api[0], trade, str(master.pk))
    # Twice.
    assert link(api[0], trade, str(master.pk)).status_code == 409


def test_link_makes_lc_drafts_generate_again(master, api):
    """The documents of a draft use the supplier's clauses, so they must be made again."""
    # Trade with an LC draft whose documents are made.
    trade = trade_with()
    # Bank.
    bank = Bank.objects.create(name="Test Bank P", swift_code="TESTPXXX")
    # Draft.
    draft = lc_for(trade, bank, "draft", generated_at="2026-01-01T00:00Z")
    # Linked.
    link(api[0], trade, str(master.pk))
    # Stored draft.
    draft.refresh_from_db()
    # To be made again.
    assert draft.generated_at is None


def test_right_covers_both_steps():
    """The command checks the trade confirmation right, which is the same as the sales contract right."""
    # Registered with its requirement.
    assert REGISTRY["linkSupplier"].required == ("supplier",)
    # Same roles.
    assert CHANGE_RULES[Area.TRADE_CONFIRMATION] == CHANGE_RULES[Area.SALES_CONTRACT]
