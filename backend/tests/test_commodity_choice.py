"""Module: tests / the commodity chosen from the Commodity Master in Step 1.
The name stays as written, the system only suggests, and MIS finds trades by the choice.
Scope: BRD S1-F02, S6-A01; defaults Q-S1-F02-1, Q-S6-F04-1
"""

import pytest

from apps.core.models import AuditEntry
from apps.core.roles import Role
from apps.masters.models import Commodity
from apps.trades.commodity_choice import suggested
from tests.helpers import client_for
from tests.test_steps_1_2 import act, approve_step_1


@pytest.fixture
def oil(db):
    """One master record whose name is written differently from the test TC."""
    # Record.
    return Commodity.objects.create(hs_code="15071000", description="Soybean Oil, crude")


def row_of(detail: dict) -> dict:
    """Purpose:  The commodity choice on the Step 1 screen.
    Inputs:   detail - the trade detail.
    Output:   its row.
    Errors:   StopIteration when it is missing.
    Security: test data only.
    Scope:    tooling
    """
    # By key.
    return next(row for row in detail["tcFields"] if row["key"] == "commodityMaster")


def test_step_1_needs_a_commodity_from_the_master(new_trade, api, oil):
    """No approval without a choice; the choice is audited by name and the written name stays."""
    # Client.
    client, _ = api
    # Nothing chosen.
    assert row_of(client.get(f"/api/trades/{new_trade.pk}").json())["value"] == ""
    # Approval names the missing choice.
    refused = act(client, new_trade, {"type": "approveStep", "step": 1})
    # Refused.
    assert refused.status_code == 409 and "commodity master" in str(refused.json())
    # Chosen.
    body = {"type": "editField", "key": "commodityMaster", "value": str(oil.pk)}
    # Shown as chosen and done.
    row = row_of(act(client, new_trade, body).json())
    # Id and state.
    assert (row["value"], row["checked"], row["found"]) == (str(oil.pk), True, False)
    # Audit row.
    entry = AuditEntry.objects.order_by("-pk").first()
    # Names, not ids.
    assert (entry.field, entry.old_value, entry.new_value) == ("Commodity in the master", "", str(oil))


def test_choice_can_be_cleared_and_must_exist(new_trade, api, oil):
    """Undo clears the choice; an unknown id is refused."""
    # Client.
    client, _ = api
    # Chosen.
    act(client, new_trade, {"type": "editField", "key": "commodityMaster", "value": str(oil.pk)})
    # Cleared.
    detail = act(client, new_trade, {"type": "revertField", "key": "commodityMaster"}).json()
    # Empty again.
    assert row_of(detail)["value"] == ""
    # Ids that are not in the master.
    for value in ("999", "x", None, 1.5):
        # Refused with a message.
        body = {"type": "editField", "key": "commodityMaster", "value": value}
        # Validation error.
        assert act(client, new_trade, body).status_code == 422


def test_choice_is_closed_after_approval(new_trade, api, oil):
    """After approval the choice cannot change."""
    # Client.
    client, _ = api
    # Approved with another record.
    approve_step_1(client, new_trade)
    # Late change.
    body = {"type": "editField", "key": "commodityMaster", "value": str(oil.pk)}
    # Refused.
    assert act(client, new_trade, body).status_code == 409


def test_only_a_single_fit_is_suggested(oil):
    """The same name or one name inside the other is suggested; a short form or two fits are not."""
    # Same name and contained name.
    assert suggested("SOYBEAN OIL, CRUDE") == suggested("Soybean Oil") == str(oil.pk)
    # Short form and empty text.
    assert suggested("CDSBO") == suggested("") == ""
    # A second fit.
    Commodity.objects.create(hs_code="15079010", description="Soybean Oil, refined")
    # Two fits, no suggestion.
    assert suggested("Soybean Oil") == ""


def test_mis_filter_finds_trades_by_the_chosen_commodity(new_trade, api, make_user, oil):
    """The MIS commodity filter sends a master id; it finds the trade by the choice, not by the name."""
    # Client.
    client, _ = api
    # Chosen before the approval.
    new_trade.commodity_master = oil
    # Stored.
    new_trade.save()
    # Confirmed.
    approve_step_1(client, new_trade)
    # Another record.
    other = Commodity.objects.create(hs_code="15119010", description="Palm Oil")
    # Finance reads the MIS.
    finance = client_for(make_user(Role.FINANCE))
    # Rows per filter value.
    found = [len(finance.get(f"/api/mis?commodity={value}").json()["rows"]) for value in (oil.pk, other.pk)]
    # Only the chosen one.
    assert found == [1, 0]
