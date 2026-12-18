"""Module: tests / correctness review fixes on Steps 1-2.
A waiting revision blocks approval; a rejected TC cannot be approved; the revision note names the
mail by its Mail id. Values are made up.
Scope: defaults Q1, Q5; BRD S1-A04
"""

from tests.helpers import review_body
from tests.test_revision_and_pick import send_revision
from tests.test_steps_1_2 import act


def check_all(client, trade) -> None:
    """Purpose:  Check every TC field of a trade.
    Inputs:   client - API client; trade - the trade.
    Output:   none.
    Errors:   AssertionError when a check is refused.
    Security: test data only.
    Scope:    tooling
    """
    # Each field on screen.
    for field in client.get(f"/api/trades/{trade.pk}").json()["tcFields"]:
        # One check.
        assert act(client, trade, review_body(field)).status_code == 200


def test_waiting_revision_blocks_approval(new_trade, api, mail_world):
    """With a revised TC waiting, Step 1 cannot be approved; the note names the mail as in-<n>."""
    # Client.
    client, _ = api
    # Every field checked.
    check_all(client, new_trade)
    # Revised TC arrives before approval.
    send_revision(mail_world, "Trade confirmation TST-TC-001 rev")
    # The note uses the Mail id.
    assert client.get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"]["mailId"].startswith("in-")
    # Approval waits for the decision.
    assert act(client, new_trade, {"type": "approveStep", "step": 1}).json()["code"] == "REVISION_PENDING"


def test_rejected_tc_cannot_be_approved(new_trade, api):
    """After Step 1 is rejected, approving it is refused."""
    # Client.
    client, _ = api
    # Every field checked.
    check_all(client, new_trade)
    # Rejected.
    assert (
        act(client, new_trade, {"type": "rejectStep", "step": 1, "reason": "Wrong terms"}).status_code == 200
    )
    # Approval refused.
    assert act(client, new_trade, {"type": "approveStep", "step": 1}).status_code == 409
