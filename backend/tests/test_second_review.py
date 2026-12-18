"""Module: tests / findings of the second review, step 3.
One ship nominated for two contracts, vessels taken off, kept and replaced, and the thread of a sent
email. Every value is made up.
Scope: defaults Q9, Q-S3-A04-1, Q-S3-F09-1, Q-S4-A04-1
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

import httpx
import pytest

from apps.core.errors import UpstreamFailed
from apps.mailbox.graph import GraphMailClient
from apps.trades.models import Stage, Trade
from apps.vessels import intake
from apps.vessels.models import VesselNomination
from tests.test_step_3 import act, confident, nominate, text, trade  # noqa: F401 - shared fixtures
from tests.test_step_3 import api as trade_api  # noqa: F401 - fixture used by name


def drop(mail_world, subject: str, **changes) -> None:
    """A nomination of the made-up ship with other words in it arrives."""
    # As written.
    body = text("vessel_nomination.txt")
    # Each change, as {old word without spaces: new word}.
    for old, new in changes.items():
        # Replaced.
        body = body.replace(old.replace("_", " "), new)
    # Arrives.
    mail_world["drop"](subject, body.replace("TST-SC-500", changes.get("contract", "TST-SC-500")))
    # Read.
    mail_world["intake"].poll()


def states() -> dict[str, str]:
    """Vessel name to status."""
    # Every nomination.
    return dict(VesselNomination.objects.values_list("vessel_name", "status"))


def test_same_ship_for_another_contract_stays_apart(trade, trade_api, mail_world, confident):
    """A ship nominated for a second contract never changes the first trade's vessel."""
    # For the first contract.
    nominate(mail_world)
    # The same ship for a contract with no trade yet, at another port.
    drop(mail_world, "Other contract", contract="TST-SC-777", Kandla="Haldia")
    # The first one, untouched.
    first = VesselNomination.objects.get(trade=trade)
    # Its port as it was.
    assert (first.reference, first.discharge_port) == ("TST-SC-500", "Kandla")
    # The second trade appears.
    other = Trade.objects.create(stage=Stage.CONTRACT, tc_reference="T", contract_reference="TST-SC-777")
    # Step 2 hook.
    intake.link_waiting(other, None)
    # It gets its own vessel.
    assert other.nominations.get().discharge_port == "Haldia"


def test_vessel_a_user_took_off_stays_off(trade, trade_api, mail_world, confident):
    """Approving Step 2 again never brings back a vessel a user unlinked."""
    # The wrong vessel.
    nominate(mail_world, "vessel_nomination_flagged.txt", "Wrong vessel")
    # Its email.
    wrong = VesselNomination.objects.get()
    # Unlinked by a user.
    answer = trade_api.patch(f"/api/mails/in-{wrong.extraction.email_id}", {"trade": None}, format="json")
    # Done.
    assert answer.status_code == 200
    # The right one.
    nominate(mail_world)
    # Step 2 approved again.
    intake.link_waiting(trade, None)
    # Still the right one only.
    assert [item.status for item in trade.nominations.all()] == ["pending"]


def two_vessels(client, trade, mail_world) -> tuple[VesselNomination, VesselNomination]:
    """Two nominations of one trade; the first is replaced by the second."""
    # First.
    nominate(mail_world)
    # Second.
    nominate(mail_world, "vessel_nomination_flagged.txt", "New vessel")
    # In order of arrival.
    return tuple(trade.nominations.order_by("pk"))


def test_kept_vessel_is_not_replaced(trade, trade_api, mail_world, confident):
    """After one of two kept vessels is turned down, its substitute joins the other one."""
    # Both.
    first, second = two_vessels(trade_api, trade, mail_world)
    # Both kept.
    act(trade_api, trade, {"type": "keepVessel", "nomination": str(first.pk)})
    # The second is turned down.
    act(trade_api, trade, {"type": "rejectVessel", "nomination": str(second.pk), "reason": "Old"})
    # A third ship arrives.
    drop(mail_world, "Third", **{"9100009": "9100011", "Test_Star": "Test Third"})
    # The kept one is still in play.
    assert (states()[first.vessel_name], list(states().values()).count("pending")) == ("pending", 2)


def test_replaced_vessel_comes_back_when_the_new_one_is_turned_down(trade, trade_api, mail_world, confident):
    """keepVessel also works when no other vessel is left."""
    # Both.
    first, second = two_vessels(trade_api, trade, mail_world)
    # The new one is turned down.
    act(trade_api, trade, {"type": "rejectVessel", "nomination": str(second.pk), "reason": "Old"})
    # The first is wanted again.
    answer = act(trade_api, trade, {"type": "keepVessel", "nomination": str(first.pk)})
    # Back in play, and replaceable as before.
    assert answer.status_code == 200 and not VesselNomination.objects.get(pk=first.pk).kept


@pytest.mark.parametrize(
    ("answers", "wanted"),
    [([[], [{"conversationId": "thread-1"}]], "thread-1"), ([[], [], []], ""), ([None, None, None], "")],
)
def test_thread_of_a_sent_email(monkeypatch, answers, wanted):
    """The thread is read from Sent Items; a copy that is late or unreadable is no failed send."""
    # A client without a sign-in.
    client = GraphMailClient.__new__(GraphMailClient)
    # Its mailbox.
    client.mailbox_root = "https://graph.example/users/x"
    # No waiting in a test.
    monkeypatch.setattr("apps.mailbox.graph.time.sleep", lambda _seconds: None)
    # Filters asked for.
    asked = []

    def get_json(_url, params):
        """One answer after the other; None stands for a failed call."""
        # Kept for the check below.
        asked.append(params["$filter"])
        # Next answer.
        found = answers[len(asked) - 1]
        # Failed call.
        if found is None:
            # As the real client does.
            raise UpstreamFailed(code="X", message="x") from httpx.HTTPError("x")
        # Graph's shape.
        return {"value": found}

    # In place of the network.
    client.get_json = get_json
    # The thread.
    assert client.thread_of("Bank's RFQ") == wanted
    # A quote inside the subject is doubled.
    assert asked[0] == "subject eq 'Bank''s RFQ'"
