"""Module: tests / Step 3 vessel nomination and compliance through the API.
A nomination email links to its trade by the contract reference; the four checks give pass, flag or
hand; approval needs every field checked and every flag or hand line accepted with a reason; a
follow-up email lands on the vessel timeline only when exactly one open trade has the vessel.
All documents in tests/data/vessel_* are made up.
Scope: SOW step 3; BRD S3-A01..S3-A07
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from rest_framework.test import APIClient

from apps.core.roles import Role
from apps.masters.models import AppSetting
from apps.trades.models import Stage, Trade, TradeConfirmation
from apps.vessels import compliance, intake
from apps.vessels.models import VesselEvent, VesselNomination

# Folder of made-up test documents.
DATA = Path(__file__).parent / "data"


def text(name: str) -> str:
    # Read one made-up document.
    return (DATA / name).read_text(encoding="utf-8")


def set_setting(key: str, value: str) -> None:
    # Create or change one admin setting.
    AppSetting.objects.update_or_create(key=key, defaults={"value": value, "description": key})


@pytest.fixture
def api(make_user):
    # Trade team user, signed in.
    client = APIClient()
    # Session sign-in.
    client.force_login(make_user(Role.TRADE))
    # The client.
    return client


@pytest.fixture
def trade(db):
    # A trade at Step 3 with its contract reference, 5,000 MT plus 2 percent.
    return Trade.objects.create(
        stage=Stage.VESSEL,
        tc_reference="TST-TC-500",
        contract_reference="TST-SC-500",
        quantity_mt=Decimal("5000"),
        tolerance="2%",
        discharge_port="Kandla Port, India",
    )


@pytest.fixture
def confident(db):
    # Readings at 60 percent count as confident; a vessel field still needs a person's check.
    set_setting("confidence_high", "50")
    # Approved class list.
    set_setting("approved_class_societies", "Test Class Register, Other Register")


def nominate(mail_world, name: str = "vessel_nomination.txt", subject: str = "Vessel nomination") -> None:
    # Email arrives.
    mail_world["drop"](subject, text(name))
    # Read it.
    mail_world["intake"].poll()


def act(client, trade, body: dict):
    # One command.
    return client.post(f"/api/trades/{trade.pk}/actions", body, format="json")


def detail(client, trade) -> dict:
    # The trade screen.
    return client.get(f"/api/trades/{trade.pk}").json()


def results(data: dict) -> dict:
    # Rule id to result.
    return {line["id"]: line["result"] for line in data["checks"]}


def check_fields(client, trade) -> None:
    # A person agrees with every vessel field.
    for field in detail(client, trade)["nominations"][0]["fields"]:
        # The port choice is not a field of the document.
        if field["key"] != "portMaster":
            # One command per field.
            body = {"type": "checkField", "doc": "q88", "key": field["key"]}
            # Accepted.
            assert act(client, trade, body).status_code == 200, field["key"]


def accept_lines(client, trade, *rules: str) -> None:
    # A reason for each line.
    for rule in rules:
        # One command per line.
        body = {"type": "ackCondition", "rule": rule, "reason": "Checked in the Q88"}
        # Accepted.
        assert act(client, trade, body).status_code == 200, rule


def test_nomination_links_by_contract_reference(trade, api, mail_world, confident):
    """The nomination links by 'Ref Ctr', shows its fields and checks, and fills the trade card."""
    # Email arrives.
    nominate(mail_world)
    # One nomination on the trade.
    nomination = VesselNomination.objects.get()
    # Linked, and its email too.
    assert (nomination.trade_id, nomination.extraction.email.trade_id) == (trade.pk, trade.pk)
    # Screen.
    data = detail(api, trade)
    # Card values.
    assert (data["vessel"], data["eta"]) == ("MT Test Star", "2025-09-20")
    # Nomination shape.
    assert (data["nominations"][0]["linkState"], data["nominations"][0]["status"]) == ("auto", "pending")
    # The hull cover has no expiry date, so insurance stays a hand line (Q-S3-F03-1).
    assert results(data) == {
        "imo": "pass",
        "capacity": "pass",
        "insurance": "hand",
        "class": "pass",
        "port": "pass",
        "age": "hand",
        "demurrage": "hand",
    }
    # Nomination email opens the timeline.
    assert data["vesselEmails"][0]["kind"] == "nomination"


def test_flagged_lines(trade, api, mail_world, confident):
    """A bad check digit, a small capacity, expired cover and an unknown society are flagged."""
    # Flagged nomination.
    nominate(mail_world, "vessel_nomination_flagged.txt")
    # The results.
    found = results(detail(api, trade))
    # Each of the four checks is flagged.
    assert [found[rule] for rule in ("imo", "capacity", "insurance", "class")] == ["flag"] * 4


def test_check_by_hand_lines():
    """Cubic metres, an empty class list and a missing IMO number give hand lines."""
    # Facts with nothing approved and capacity in cubic metres.
    facts = compliance.Facts(
        values={
            "cargo_capacity_m3": "12,000 m3",
            "insurance_status": "Test Mutual Club",
            "hm_insurance": "Test Hull Insurers",
            "classification_society": "Test",
        },
        need_mt=5100,
        on_date=date(2025, 9, 20),
        on_label="the ETA",
        societies=(),
    )
    # Every line needs a person.
    assert {line.result for line in compliance.run_checks(facts)} == {"hand"}


def test_approval_needs_a_reason_for_each_open_line(trade, api, mail_world, confident):
    """Approval is refused (409) while a line is open, and allowed once it is accepted with a reason."""
    # Email arrives.
    nominate(mail_world)
    # Every field checked, and the two lines without a limit accepted.
    check_fields(api, trade)
    # Age and demurrage.
    accept_lines(api, trade, "age", "demurrage")
    # Insurance still open.
    assert "Insurance" in act(api, trade, {"type": "approveStep", "step": 3}).json()["detail"]
    # A pass line cannot be accepted.
    assert act(api, trade, {"type": "ackCondition", "rule": "imo", "reason": "Seen"}).status_code == 409
    # A reason is needed.
    assert act(api, trade, {"type": "ackCondition", "rule": "insurance", "reason": " "}).status_code == 422
    # Accepted with a reason.
    ack = {"type": "ackCondition", "rule": "insurance", "reason": "Hull cover seen in the Q88"}
    # Sent.
    assert act(api, trade, ack).json()["accepted"]["insurance"] == "Hull cover seen in the Q88"
    # Now it approves.
    assert act(api, trade, {"type": "approveStep", "step": 3}).status_code == 200
    # Nomination approved and Step 4 open.
    assert (VesselNomination.objects.get().status, Trade.objects.get().stage) == ("approved", Stage.FINANCING)


def test_every_vessel_field_needs_a_check(trade, api, mail_world):
    """A confident reading does not count: a person checks each field (doc q88)."""
    # Every reading is confident.
    set_setting("confidence_high", "1")
    # Email arrives.
    nominate(mail_world)
    # Every hand line accepted.
    for rule in ("capacity", "insurance", "class", "imo", "port", "age", "demurrage"):
        # Some lines pass and are refused; that is fine here.
        act(api, trade, {"type": "ackCondition", "rule": rule, "reason": "Checked in the Q88"})
    # Fields still open.
    assert "vessel field" in act(api, trade, {"type": "approveStep", "step": 3}).json()["detail"]
    # Check each field.
    check_fields(api, trade)
    # Now it approves.
    assert act(api, trade, {"type": "approveStep", "step": 3}).status_code == 200


def test_wrong_role_is_refused(trade, mail_world, make_user):
    """A Treasury user cannot change Step 3."""
    # Email arrives.
    nominate(mail_world)
    # Treasury user.
    client = APIClient()
    # Signed in.
    client.force_login(make_user(Role.TREASURY))
    # Refused.
    assert act(client, trade, {"type": "ackCondition", "rule": "insurance", "reason": "x"}).status_code == 403


def test_follow_up_email_lands_on_the_timeline(trade, api, mail_world, confident):
    """An ETA update links by vessel name ('Test Star' matches 'MT Test Star') and moves the ETA."""
    # Nomination first.
    nominate(mail_world)
    # Update arrives.
    nominate(mail_world, "vessel_update_eta.txt", "ETA update MT Test Star")
    # Screen.
    data = detail(api, trade)
    # Timeline and card.
    assert ([e["kind"] for e in data["vesselEmails"]], data["eta"]) == (["nomination", "eta"], "2025-09-25")


def test_ambiguous_vessel_name_stays_unlinked(trade, api, mail_world, confident):
    """When two open trades share the vessel, the update is not linked to either."""
    # Nomination of the first trade.
    nominate(mail_world)
    # A second trade with the same vessel.
    other = Trade.objects.create(stage=Stage.VESSEL, tc_reference="TST-TC-501")
    # Its nomination.
    VesselNomination.objects.create(trade=other, vessel_name="Test Star")
    # Update arrives.
    nominate(mail_world, "vessel_update_eta.txt", "ETA update MT Test Star")
    # No event beyond the nomination, and the email has no trade.
    assert VesselEvent.objects.exclude(kind="nomination").count() == 0
    # The update email stays unlinked.
    assert Trade.objects.get(pk=trade.pk).inbound_emails.count() == 1


def test_reopen_step_1_without_nomination(api, db):
    """Reopening Step 1 on a trade with no nomination runs the Step 3 hooks without failing."""
    # Trade at Step 2.
    trade = Trade.objects.create(stage=Stage.CONTRACT, tc_reference="TST-TC-502")
    # With its confirmed TC.
    TradeConfirmation.objects.create(trade=trade, status="confirmed")
    # Reopen.
    assert act(api, trade, {"type": "reopenStep", "step": 1, "reason": "Price corrected"}).status_code == 200


def test_reject_vessel_records_the_decision(trade, api, mail_world, confident):
    """rejectVessel needs a reason, sends nothing and leaves the trade waiting for another vessel."""
    # Email arrives.
    nominate(mail_world)
    # The nomination.
    body = {"type": "rejectVessel", "nomination": str(VesselNomination.objects.get().pk), "reason": ""}
    # A reason is needed.
    assert act(api, trade, body).status_code == 422
    # With a reason.
    data = act(api, trade, body | {"reason": "Vessel too small for the berth"}).json()
    # Not accepted, with who decided.
    assert (data["nominations"][0]["status"], data["vessel"]) == ("notAccepted", None)
    # Nothing to approve now.
    assert act(api, trade, {"type": "approveStep", "step": 3}).status_code == 409


def test_nomination_before_contract_waits_then_links(trade, mail_world, confident):
    """A nomination whose reference matches no trade waits, then links when the contract is approved."""
    # Contract reference not known yet.
    Trade.objects.filter(pk=trade.pk).update(contract_reference="")
    # Email arrives.
    nominate(mail_world)
    # Unlinked.
    assert VesselNomination.objects.get().trade_id is None
    # Step 2 approval sets the reference; its hook links the nomination.
    trade.contract_reference = "TST-SC-500"
    # Hook.
    intake.link_waiting(trade, None)
    # Linked.
    assert VesselNomination.objects.get().trade_id == trade.pk


def test_port_change_and_voyage_close(trade, api, mail_world, confident):
    """A port change is applied only when accepted; the voyage closes only after approval."""
    # Email arrives.
    nominate(mail_world)
    # A port change event on the nomination.
    nomination = VesselNomination.objects.get()
    # Made-up port change.
    event = VesselEvent.objects.create(
        nomination=nomination, kind="portchange", event_at=nomination.created_at, port="Haldia"
    )
    # Accepted.
    assert act(api, trade, {"type": "acceptPortChange", "event": str(event.pk)}).status_code == 200
    # The vessel record follows.
    assert VesselNomination.objects.get().discharge_port == "Haldia"
    # Not approved yet: the voyage cannot close.
    assert act(api, trade, {"type": "closeVoyage", "reason": "Discharged"}).status_code == 409
    # The new port is not the contract's, so it needs a reason too.
    accept_lines(api, trade, "insurance", "age", "demurrage", "port")
    # Every field checked.
    check_fields(api, trade)
    # Approve.
    assert act(api, trade, {"type": "approveStep", "step": 3}).status_code == 200
    # Close the voyage.
    assert (
        act(api, trade, {"type": "closeVoyage", "reason": "Discharge finished"}).json()["voyageClosed"]
        is True
    )
