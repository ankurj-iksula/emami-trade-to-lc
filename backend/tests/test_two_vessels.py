"""Module: tests / one contract on several vessels.
A user keeps two vessels on one contract; each has its own review, financing request, quantity, LC
drafts and MIS rows, and the vessels together stay within the contract quantity plus tolerance. An LC
the bank already has goes on when only a vessel is added. Every name and number is made up.
Scope: SOW steps 3 to 6; BRD S3-A02, S4-A02, S4-F10, S4-M04, S5-A03; default Q-S4-A02-1
"""

from datetime import date

import pytest
from django.utils import timezone

from apps.core.roles import Role
from apps.financing import records
from apps.financing.models import FinancingRequest
from apps.lc.models import LCApplication
from apps.lc.sources import live_values
from apps.reports.facts import on_time, vessels_of
from apps.reports.misfilters import TESTS
from apps.reports.tranches import tranches_of
from apps.vessels.models import VesselEvent, VesselNomination
from tests import test_step_5
from tests.conftest import DATA
from tests.helpers import client_for
from tests.mis_helpers import column_of, table_of
from tests.test_step_3 import (  # noqa: F401 - shared fixtures
    act,
    api,
    confident,
    detail,
    nominate,
    set_setting,
    trade,
)

# A key of the second vessel's email.
SECOND = "vessel_nomination_flagged.txt"


@pytest.fixture
def two(trade, api, mail_world, confident):  # noqa: F811
    """A trade whose second nomination took the place of the first, and the first one's id."""
    # First vessel.
    nominate(mail_world)
    # Its id.
    first = VesselNomination.objects.get()
    # Second vessel.
    nominate(mail_world, SECOND, "New nomination")
    # Both records.
    return {"trade": trade, "api": api, "mail": mail_world, "first": first}


def keep(two) -> dict:
    """The user says the contract ships on the first vessel too."""
    # One command.
    answer = act(two["api"], two["trade"], {"type": "keepVessel", "nomination": str(two["first"].pk)})
    # Accepted.
    assert answer.status_code == 200, answer.json()
    # The screen.
    return answer.json()


def test_user_keeps_both_vessels(two):
    """By default the new vessel takes the place of the first; keepVessel puts the first one back."""
    # Substituted.
    states = [item["status"] for item in detail(two["api"], two["trade"])["nominations"]]
    # Newest first.
    assert states == ["pending", "substituted"]
    # Kept.
    data = keep(two)
    # Both in play, each with its own checklist.
    assert [item["status"] for item in data["nominations"]] == ["pending", "pending"]
    # Two checklists.
    assert [len(item["checks"]) for item in data["vessels"]] == [7, 7]
    # Both names on the trade card.
    assert data["vessel"].count(" and ") == 1
    # A vessel that is in play cannot be kept again.
    body = {"type": "keepVessel", "nomination": str(two["first"].pk)}
    # 409.
    assert act(two["api"], two["trade"], body).status_code == 409


def test_command_names_the_vessel(two):
    """With two vessels a command without a vessel is refused; approval names the vessel of each reason."""
    # Two vessels.
    keep(two)
    # A reason for a line, without a vessel.
    body = {"type": "ackCondition", "rule": "insurance", "reason": "Seen"}
    # Refused.
    assert act(two["api"], two["trade"], body).json()["code"] == "VESSEL_NOT_NAMED"
    # For the first vessel.
    data = act(two["api"], two["trade"], body | {"nomination": str(two["first"].pk)}).json()
    # Only that one has the reason.
    assert [bool(item["accepted"]) for item in data["vessels"]] == [False, True]
    # Approval.
    answer = act(two["api"], two["trade"], {"type": "approveStep", "step": 3}).json()["detail"]
    # Each reason with its vessel.
    assert f"{two['first'].vessel_name}: Check every vessel field first." in answer


def test_new_nomination_joins_several_vessels(two):
    """With two vessels a third one never takes a place by itself."""
    # Two vessels.
    keep(two)
    # Another nomination of the same contract.
    text = (DATA / "vessel_nomination.txt").read_text(encoding="utf-8").replace("9100009", "9100011")
    # Another name.
    two["mail"]["drop"]("Vessel nomination", text.replace(two["first"].vessel_name, "MT TEST THIRD"))
    # Read it.
    two["mail"]["intake"].poll()
    # Three in play.
    assert len(detail(two["api"], two["trade"])["vessels"]) == 3


def test_update_goes_to_the_vessel_it_names(two):
    """A follow-up email joins the timeline of the vessel it names."""
    # Two vessels.
    keep(two)
    # An ETA update of the first vessel.
    nominate(two["mail"], "vessel_update_eta.txt", "ETA update")
    # On the first vessel only.
    assert VesselEvent.objects.get(kind="eta").nomination == two["first"]


@pytest.fixture
def split(db, tmp_path, settings, make_user):
    """A 2,000 MT trade at Step 4 with two approved vessels and their requests."""
    # The world of the Step 5 tests: one vessel, 1,000 MT at each of two banks, approved.
    world = test_step_5.world.__wrapped__(db, tmp_path, settings, make_user)
    # The first vessel is approved.
    VesselNomination.objects.update(status="approved")
    # Treasury users.
    world["treasury"] = [client_for(make_user(Role.TREASURY)) for _ in range(2)]
    # Ready.
    return world


def add_vessel(world) -> tuple[str, str]:
    """Step 3 is reopened and approved with a second vessel; gives the ids of both requests."""
    # Trade.
    trade = world["trade"]  # noqa: F811
    # Reopened by the Trade team, as the step engine does it.
    test_step_5.done(world["users"][0], trade, {"type": "reopenStep", "step": 3, "reason": "Second vessel"})
    # Both vessels approved.
    VesselNomination.objects.create(trade=trade, vessel_name="MT TEST MOON")
    # The decision of Step 3.
    trade.nominations.update(status="approved")
    # Back at Step 4.
    trade.refresh_from_db()
    # Stage.
    trade.stage = "financing"
    # Saved.
    trade.save()
    # The hook of Step 3.
    records.create_on_vessel_approval(trade, None)
    # First vessel first.
    return tuple(str(pk) for pk in FinancingRequest.objects.order_by("pk").values_list("pk", flat=True))


def send(client, trade, body: dict) -> dict:  # noqa: F811
    """Send one command that must succeed."""
    # One POST.
    answer = client.post(f"/api/trades/{trade.pk}/actions", body, format="json")
    # Succeeded, or show why not.
    assert answer.status_code == 200, answer.json()
    # The screen.
    return answer.json()


def finance(world, requests: tuple, sizes: tuple[int, int]) -> str:
    """Treasury gives each vessel its quantity at bank Alpha; returns the answer to the submission."""
    # Who enters, the trade and the bank.
    client, trade, (alpha, beta) = world["treasury"][0], world["trade"], world["banks"]  # noqa: F811
    # Each vessel.
    for request, size in zip(requests, sizes, strict=True):
        # Its quantity, then the same quantity at the bank.
        for body in (
            {"type": "setVesselQuantity", "qty": size},
            {"type": "setAllocation", "bank": str(alpha.pk), "qty": size},
            {"type": "setAllocation", "bank": str(beta.pk), "qty": 0},
            {"type": "editQuote", "bank": str(alpha.pk), "key": "fundingCode", "value": "FC1"},
            {"type": "editQuote", "bank": str(alpha.pk), "key": "confPct", "value": "0"},
            {"type": "editQuote", "bank": str(alpha.pk), "key": "refRate", "value": "SOFR"},
            {"type": "editQuote", "bank": str(alpha.pk), "key": "validUntil", "value": "2999-12-31"},
        ):
            # For this vessel.
            send(client, trade, body | {"request": request})
    # Submitted once for both.
    answer = client.post(f"/api/trades/{trade.pk}/actions", {"type": "submitAllocation"}, format="json")
    # Its message, or "".
    return answer.json().get("detail", "")


def test_vessels_stay_within_the_contract(split):
    """Together at most 2,040 MT; a vessel without a quantity or with another bank total is refused."""
    # Two requests.
    requests = add_vessel(split)
    # A command without a request is refused.
    body = {"type": "setVesselQuantity", "qty": 5}
    # 409.
    answer = split["treasury"][0].post(f"/api/trades/{split['trade'].pk}/actions", body, format="json")
    # Plain refusal.
    assert answer.json()["code"] == "REQUEST_NOT_NAMED"
    # 2,200 MT is above 2,000 plus 2 percent.
    assert "up to 2,040 MT" in finance(split, requests, (1200, 1000))
    # A vessel with no quantity.
    assert "Enter the quantity that MT TEST carries." in finance(split, requests, (0, 1000))
    # Less than the contract is allowed.
    assert finance(split, requests, (1200, 600)) == ""


def approve_both(split) -> dict:
    """Both vessels financed at bank Alpha, 1,200 and 800 MT, and approved; gives the screen."""
    # Submitted.
    assert finance(split, add_vessel(split), (1200, 800)) == ""
    # Approved by a second user.
    return send(split["treasury"][1], split["trade"], {"type": "approveAllocation"})


def test_one_approval_covers_both_vessels(split):
    """One approval covers both requests; the MIS has a row for each vessel."""
    # Approved.
    data = approve_both(split)
    # Both, newest vessel first.
    assert [(item["vessel"], item["status"], item["vesselQty"]) for item in data["financings"]] == [
        ("MT TEST MOON", "approved", 800.0),
        ("MT TEST", "approved", 1200.0),
    ]
    # One MIS row for each, with its own vessel.
    rows, _at = tranches_of(split["trade"])
    # Vessel and quantity.
    assert [(row["vessel"], row["allocatedMt"]) for row in rows] == [
        ("MT TEST", 1200.0),
        ("MT TEST MOON", 800.0),
    ]


@pytest.mark.parametrize(
    ("second", "answer"), [(date(2026, 1, 31), True), (date(2026, 2, 1), False), (None, None)]
)
def test_contract_is_on_time_when_every_vessel_is(second, answer):
    """The last shipment day is 31 January: one late vessel makes the contract late."""
    # The first vessel left in time, and is not the newest.
    assert on_time([date(2026, 1, 10), second], date(2026, 1, 31)) is answer


def test_mis_finds_each_vessel_before_the_bank_split(split):
    """Before the allocation is approved the MIS row names both vessels, and the filter finds each."""
    # Two approved vessels.
    add_vessel(split)
    # Lookup of the two names.
    names = [name for name, _etd in vessels_of([split["trade"].pk])[split["trade"].pk]]
    # In the order of the nominations.
    assert names == ["MT TEST", "MT TEST MOON"]
    # A row as the MIS has it.
    row = {"_vessels": names}
    # Each name alone finds it; another one does not.
    found = [TESTS["vessel"](row, name) for name in ("mv test", "MT TEST MOON", "MT OTHER")]
    # Checked.
    assert found == [True, True, False]


def test_same_bank_gets_an_lc_for_each_vessel(split):
    """The same bank gets one LC for each vessel, and a command must say which LC it means."""
    # Approved.
    approve_both(split)
    # LC drafts.
    data = test_step_5.done(split["users"][0], split["trade"], {"type": "createLc"})
    # Same bank, two vessels.
    assert [(item["vessel"], item["qty"]) for item in data["packs"]] == [
        ("MT TEST", 1200.0),
        ("MT TEST MOON", 800.0),
    ]
    # A command that names only the bank is refused.
    body = {
        "type": "editSwift",
        "bank": str(split["banks"][0].pk),
        "key": "partialShipment",
        "value": "ALLOWED",
    }
    # Which LC.
    assert test_step_5.act(split["users"][0], split["trade"], body).json()["code"] == "PACK_NOT_NAMED"
    # With the LC it works.
    named = body | {"lc": data["packs"][1]["id"]}
    # Accepted.
    assert test_step_5.act(split["users"][0], split["trade"], named).status_code == 200


def test_exports_name_the_vessel(split):
    """The allocation export has a row for each vessel; the LC export gives the LC that is named."""
    # Approved, with both LCs.
    approve_both(split)
    # LC drafts.
    packs = test_step_5.done(split["users"][0], split["trade"], {"type": "createLc"})["packs"]
    # The allocation.
    filters = {"trade": str(split["trade"].pk)}
    # Its vessels; the bank with no quantity is listed too.
    found = column_of(table_of(split["treasury"][0], "/api/exports/allocation", filters), "Vessel")
    # Both.
    assert set(found) == {"MT TEST", "MT TEST MOON"}
    # The cells of each LC's own export.
    cells = [
        str(table_of(client_for(split["users"][0]), "/api/exports/pack", chosen)[1])
        for chosen in (filters | {"bank": pack["bank"], "lc": pack["id"]} for pack in packs)
    ]
    # 1,200 and 800 MT at USD 1,174; the first LC is not the newest, and is found by its id.
    assert "1,408,800" in cells[0] and "939,200" in cells[1]


def sent_lc(world) -> LCApplication:
    """The LC of bank Alpha for the first vessel, already with the bank."""
    # One vessel with 1,200 MT.
    trade = world["trade"]  # noqa: F811
    # Drafts of the approved allocation.
    test_step_5.done(world["users"][0], trade, {"type": "createLc"})
    # Bank Alpha's.
    app = LCApplication.objects.get(bank=world["banks"][0])
    # With the terms that finance() enters again.
    app.allocation.quote.__class__.objects.update(confirmation_cost_pct=0, reference_rate="SOFR")
    # On the LC too.
    LCApplication.objects.filter(pk=app.pk).update(confirmation_pct=0)
    # As stored.
    app.refresh_from_db()
    # The other bank's draft is cancelled.
    LCApplication.objects.exclude(pk=app.pk).delete()
    # Sent, with its values frozen.
    app.status, app.sent_at, app.values = "sent", timezone.now(), live_values(app)
    # Saved.
    app.save()
    # The LC.
    return app


@pytest.mark.parametrize(("size", "state"), [(1000, "sent"), (900, "cancelled")])
def test_sent_lc_goes_on_when_nothing_changed(split, size, state):
    """Adding a vessel keeps the LC the bank has; another quantity on it means a new draft."""
    # LC of 1,000 MT at bank Alpha.
    app = sent_lc(split)
    # The same terms as approved before.
    quote = app.allocation.quote
    # Its tenor stays; the entry below sets the same funding code.
    assert quote.funding_code == "FC1"
    # Second vessel.
    assert finance(split, add_vessel(split), (size, 800)) == ""
    # On hold meanwhile.
    assert LCApplication.objects.get(pk=app.pk).status == "onHold"
    # Approved.
    send(split["treasury"][1], split["trade"], {"type": "approveAllocation"})
    # Remade.
    body = {"type": "remakeLc", "reason": "Second vessel"}
    # The packs after it.
    packs = test_step_5.done(split["users"][0], split["trade"], body)["packs"]
    # What became of the first LC.
    app.refresh_from_db()
    # Still with the bank, or cancelled.
    assert app.status == state
    # One live LC for each vessel.
    assert sorted(item["vessel"] for item in packs if not item["cancelled"]) == ["MT TEST", "MT TEST MOON"]


def test_kept_vessel_gets_its_request_back(split):
    """The closed request of a substituted vessel opens again when a user keeps the vessel."""
    # Trade.
    item = split["trade"]
    # First vessel substituted by another one.
    item.nominations.update(status="substituted")
    # The new one.
    VesselNomination.objects.create(trade=item, vessel_name="MT TEST MOON", status="approved")
    # Request for the new vessel; the old one is closed.
    records.create_on_vessel_approval(item, None)
    # One is live.
    assert len(records.live_requests(item)) == 1
    # Both approved.
    item.nominations.update(status="approved")
    # Hook again.
    records.create_on_vessel_approval(item, None)
    # Both live, none closed, no third one.
    assert [bool(request.closed_at) for request in records.live_requests(item)] == [False, False]
