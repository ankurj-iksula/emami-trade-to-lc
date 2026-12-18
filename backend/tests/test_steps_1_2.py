"""Module: tests / steps 1 and 2 through the API.
A Trade Confirmation email becomes a trade; the Trade team checks and approves it with commands on
POST /api/trades/{id}/actions; the Sales Contract email links by the TC number, is compared field by
field, and is approved once every difference has a decision. Covers the step engine (approve,
undo, reject, reopen) and the command engine (unknown, incomplete, role).
Scope: SOW steps 1-2; BRD S1-A01..S1-A05, S2-A01..S2-A05
"""

from decimal import Decimal
from pathlib import Path

from rest_framework.test import APIClient

from apps.core.audit import trade_history
from apps.core.roles import Role
from apps.trades.models import Stage, Trade
from tests.helpers import review_body

# Folder of made-up test documents.
DATA = Path(__file__).parent / "data"
# Made-up Trade Confirmation body in "Label: value" lines.
TC_BODY = (DATA / "trade_confirmation.txt").read_text(encoding="utf-8")
# Made-up Sales Contract body; origin differs on purpose.
SC_BODY = (DATA / "sales_contract.txt").read_text(encoding="utf-8")


def act(client, trade, body: dict):
    """Purpose:  Send one command for a trade.
    Inputs:   client; trade; body - the command.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One POST.
    return client.post(f"/api/trades/{trade.pk}/actions", body, format="json")


def approve_step_1(client, trade) -> None:
    """Purpose:  Check every TC field and approve Step 1.
    Inputs:   client; trade.
    Output:   none.
    Errors:   AssertionError when a call fails.
    Security: test data only.
    Scope:    tooling
    """
    # Fields on screen.
    fields = client.get(f"/api/trades/{trade.pk}").json()["tcFields"]
    # Check each; a commodity that is already chosen stays.
    for field in [row for row in fields if row["key"] != "commodityMaster" or not row["checked"]]:
        # One command.
        assert act(client, trade, review_body(field)).status_code == 200
    # Approve.
    assert act(client, trade, {"type": "approveStep", "step": 1}).status_code == 200


def test_anonymous_gets_401(db):
    """Without a session the API answers 401 so the screen can send the user to sign in."""
    # Plain client.
    assert APIClient().get("/api/trades").status_code == 401


def test_tc_email_makes_one_pending_trade(new_trade, api):
    """A TC email becomes one trade at Step 1, listed in the screen shape."""
    # Client.
    client, _ = api
    # List.
    rows = client.get("/api/trades").json()
    # One trade at Step 1 with its TC number.
    assert (len(rows), rows[0]["tc"], rows[0]["current"], rows[0]["status"]["1"]) == (
        1,
        "TST-TC-001",
        1,
        "active",
    )


def test_repeat_tc_is_recorded_not_duplicated(new_trade, mail_world):
    """The same TC number again makes no second trade and is written to the trade's history."""
    # Same TC again.
    mail_world["drop"]("Trade confirmation TST-TC-001 again", TC_BODY)
    # Read it.
    mail_world["intake"].poll()
    # Still one trade.
    assert Trade.objects.count() == 1
    # History names the repeat.
    assert trade_history(new_trade.pk).filter(action="TC_DUPLICATE").exists()


def test_step_1_needs_every_field_checked(new_trade, api):
    """Approval is refused with 409 until every field is checked, then copies the values."""
    # Client.
    client, _ = api
    # Too early.
    assert act(client, new_trade, {"type": "approveStep", "step": 1}).status_code == 409
    # Check all and approve.
    approve_step_1(client, new_trade)
    # Values on the trade and next step.
    new_trade.refresh_from_db()
    # Quantity, price and stage.
    expected = (Decimal("5000"), Decimal("1174.00"), Stage.CONTRACT)
    # Compare.
    assert (new_trade.quantity_mt, new_trade.price_per_mt, new_trade.stage) == expected


def test_edit_field_wins_and_revert_restores(new_trade, api):
    """An edited value is marked edited; revert puts back the value as read."""
    # Client.
    client, _ = api
    # Edit the quantity.
    detail = act(client, new_trade, {"type": "editField", "key": "quantity", "value": "4000 MT"}).json()
    # Edited and checked.
    edited = next(f for f in detail["tcFields"] if f["key"] == "quantity")
    # Shape.
    assert (edited["value"], edited["edited"], edited["checked"]) == ("4000 MT", True, True)
    # Revert.
    detail = act(client, new_trade, {"type": "revertField", "key": "quantity"}).json()
    # Back to the reading.
    assert next(f for f in detail["tcFields"] if f["key"] == "quantity")["edited"] is False


def test_audit_role_is_refused(new_trade, make_user):
    """Audit users view trades but every command answers 403."""
    # Audit client.
    client = APIClient()
    # Sign in.
    client.force_login(make_user(Role.AUDIT))
    # View works.
    assert client.get(f"/api/trades/{new_trade.pk}").status_code == 200
    # Command refused.
    assert act(client, new_trade, {"type": "checkField", "key": "quantity"}).status_code == 403


def test_bad_commands_are_refused(new_trade, api):
    """Unknown commands, missing values, non-object bodies and empty reasons answer 422."""
    # Client.
    client, _ = api
    # Unknown.
    assert act(client, new_trade, {"type": "dropTables"}).status_code == 422
    # Missing value.
    assert act(client, new_trade, {"type": "editField", "key": "quantity"}).status_code == 422
    # Not an object.
    assert client.post(f"/api/trades/{new_trade.pk}/actions", [1], format="json").status_code == 422
    # Reject needs a reason.
    assert act(client, new_trade, {"type": "rejectStep", "step": 1, "reason": " "}).status_code == 422


def test_undo_only_the_latest_approval(new_trade, api, make_user):
    """Undo works right after an approval and is refused once another command followed."""
    # Client and a second Trade user.
    client, other = api[0], make_user(Role.TRADE)
    # Approve Step 1.
    approve_step_1(client, new_trade)
    # Undo.
    assert act(client, new_trade, {"type": "undoApprove", "step": 1}).status_code == 200
    # Back at Step 1.
    assert Trade.objects.get(pk=new_trade.pk).stage == Stage.CONFIRMATION
    # Approve again, then another command.
    approve_step_1(client, new_trade)
    # Reassign follows the approval.
    assert act(client, new_trade, {"type": "reassign", "owner": other.get_username()}).status_code == 200
    # Too late to undo.
    assert act(client, new_trade, {"type": "undoApprove", "step": 1}).status_code == 409


def open_differences(client, trade, mail_world) -> list[dict]:
    """Purpose:  Approve Step 1, deliver the test contract and return the rows that need a decision.
    Inputs:   client; trade; mail_world - fixture.
    Output:   the var and new CompareRow dicts.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Step 1 done.
    approve_step_1(client, trade)
    # Contract email whose subject carries the TC number.
    mail_world["drop"]("Sales contract ALPHA-520-77 / TST-TC-001", SC_BODY)
    # Read it.
    mail_world["intake"].poll()
    # Rows on screen that need a decision.
    return [r for r in client.get(f"/api/trades/{trade.pk}").json()["compare"] if r["kind"] in ("var", "new")]


def decide(client, trade, row: dict, choice: tuple) -> int:
    """Purpose:  Send one decideVariance command.
    Inputs:   client; trade; row - the CompareRow; choice - (decision,) or (decision, reason).
    Output:   the status code.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Decision.
    body = {"type": "decideVariance", "field": row["field"], "decision": choice[0]}
    # Reason only when given.
    body |= {"note": choice[1]} if len(choice) > 1 else {}
    # One command.
    return act(client, trade, body).status_code


def test_every_decision_needs_a_reason(new_trade, api, mail_world):
    """The contract links by TC number; a decision without a reason is refused."""
    # Client.
    client, _ = api
    # Open differences.
    rows = open_differences(client, new_trade, mail_world)
    # Origin differs.
    assert any(r["field"].lower().startswith("origin") for r in rows)
    # Approval refused while differences are open.
    assert act(client, new_trade, {"type": "approveStep", "step": 2}).status_code == 409
    # Accept and reject both need a reason (default Q4).
    assert (
        decide(client, new_trade, rows[0], "accepted"),
        decide(client, new_trade, rows[0], "rejected"),
    ) == (
        422,
        422,
    )


def test_decided_contract_is_approved_and_wins(new_trade, api, mail_world):
    """With every difference decided with a reason, Step 2 approves and contract values win."""
    # Client.
    client, _ = api
    # Open differences.
    rows = open_differences(client, new_trade, mail_world)
    # The first is rejected.
    assert decide(client, new_trade, rows[0], ("rejected", "Seller to amend")) == 200
    # The others are accepted.
    for row in rows[1:]:
        # One command each.
        assert decide(client, new_trade, row, ("accepted", "Same meaning")) == 200
    # Approve.
    assert act(client, new_trade, {"type": "approveStep", "step": 2}).status_code == 200
    # Fresh copy.
    new_trade.refresh_from_db()
    # Contract number, origin and stage.
    assert (new_trade.contract_reference, new_trade.origin, new_trade.stage) == (
        "ALPHA-520-77",
        "Brazil",
        Stage.VESSEL,
    )


def test_reopen_step_1_needs_a_reason(new_trade, api):
    """Reopening a done step needs a reason and brings the trade back to that step."""
    # Client.
    client, _ = api
    # Step 1 done.
    approve_step_1(client, new_trade)
    # No reason.
    assert act(client, new_trade, {"type": "reopenStep", "step": 1, "reason": ""}).status_code == 422
    # With reason.
    assert (
        act(
            client, new_trade, {"type": "reopenStep", "step": 1, "reason": "Broker corrected the price"}
        ).status_code
        == 200
    )
    # Back at Step 1 with the TC open again.
    assert Trade.objects.get(pk=new_trade.pk).confirmation.status == "pending"
