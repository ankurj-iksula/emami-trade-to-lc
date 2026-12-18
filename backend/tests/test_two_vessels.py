"""Module: tests / one contract on several vessels.
A user keeps two vessels on one contract; each has its own review, financing request, quantity, LC
drafts and MIS rows, and the vessels together stay within the contract quantity plus tolerance. An LC
the bank already has goes on when only a vessel is added. Every name and number is made up.
Scope: SOW steps 3 to 6; BRD S3-A02, S4-A02, S4-F10, S4-M04, S5-A03; default Q-S4-A02-1
"""

from datetime import date

import pytest
from django.utils import timezone

from apps.extraction.routing import trade_changed
from apps.financing.goahead import ready
from apps.lc.models import LCApplication
from apps.plan.edit import change_line, remove_line
from apps.plan.lines import line_named, lines_of
from apps.plan.models import LCLine
from apps.plan.totals import total_reason
from apps.reports.facts import on_time, vessels_of
from apps.reports.misfilters import TESTS
from apps.reports.tranches import tranches_of
from apps.vessels.models import VesselEvent, VesselNomination
from tests import test_step_5
from tests.conftest import DATA
from tests.helpers import client_for
from tests.line_helpers import released_line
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
    """A 2,000 MT trade with two approved vessels: 1,200 and 800 MT, both at bank Alpha, released."""
    # The world of the Step 5 tests: one vessel, 1,000 MT at each of two banks.
    world = test_step_5.world.__wrapped__(db, tmp_path, settings, make_user)
    # Its trade and first bank.
    item, alpha = world["trade"], world["banks"][0]
    # Second vessel.
    VesselNomination.objects.create(trade=item, vessel_name="MT TEST MOON", status="approved")
    # The old lines go.
    for old in world["lines"]:
        # As finance does it.
        remove_line(LCLine.objects.get(pk=old.pk), world["finance"])
    # A line for each vessel.
    world["lines"] = [
        released_line(item, alpha, world["finance"], qty=size, nomination=vessel)
        for vessel, size in zip(item.nominations.order_by("pk"), (1200, 800), strict=True)
    ]
    # Ready.
    return world


def test_lines_together_fit_the_contract(split):
    """Together the lines must total 1,960 to 2,040 MT before Step 4 can be approved."""
    # Both lines fit.
    assert total_reason(split["trade"], lines_of(split["trade"])) == ""
    # One grows.
    change_line(line_named(split["lines"][0].pk), {"qty": 1300}, split["finance"])
    # Too much, and the go-ahead of that line is gone.
    assert ready(split["trade"]) == [
        "The LC lines total 2,100 MT. They must total 1,960 to 2,040 MT.",
        f"The finance go-ahead is missing for {split['lines'][0]}.",
    ]


def test_mis_has_a_row_for_each_vessel(split):
    """Each line has its own row with its own vessel."""
    # Vessel and quantity.
    assert [(row["vessel"], row["allocatedMt"]) for row in tranches_of(split["trade"])] == [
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


def test_mis_finds_each_vessel_before_the_lines(split):
    """The MIS row names both vessels, and the filter finds each."""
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


def live_packs(world) -> list[dict]:
    """The packs of the trade that are not cancelled, oldest line first."""
    # The trade screen.
    data = client_for(world["users"][0]).get(f"/api/trades/{world['trade'].pk}").json()
    # By line.
    return sorted((item for item in data["packs"] if item["line"]), key=lambda item: int(item["line"]))


def test_same_bank_gets_an_lc_for_each_vessel(split):
    """The same bank gets one LC for each vessel, and a command names its line."""
    # Same bank, two vessels.
    assert [(item["vessel"], item["qty"]) for item in live_packs(split)] == [
        ("MT TEST", 1200.0),
        ("MT TEST MOON", 800.0),
    ]
    # A change of one LC.
    body = {"type": "editSwift", "line": str(split["lines"][1].pk), "key": "goods", "value": "Own text"}
    # Accepted.
    test_step_5.done(split["users"][0], split["trade"], body)
    # Only on that LC.
    assert [item["edits"] for item in live_packs(split)] == [{}, {"goods": "Own text"}]


def test_exports_name_the_vessel(split):
    """The line export has a row for each vessel; the LC export gives the LC that is named."""
    # The lines.
    filters = {"trade": str(split["trade"].pk)}
    # Their vessels.
    found = column_of(table_of(client_for(split["finance"]), "/api/exports/allocation", filters), "Vessel")
    # Both.
    assert found == ["MT TEST", "MT TEST MOON"]
    # The cells of each LC's own export.
    cells = [
        str(table_of(client_for(split["users"][0]), "/api/exports/pack", chosen)[1])
        for chosen in (filters | {"bank": item["bank"], "lc": item["id"]} for item in live_packs(split))
    ]
    # 1,200 and 800 MT at USD 1,174; the first LC is not the newest, and is found by its id.
    assert "1,408,800" in cells[0] and "939,200" in cells[1]
    # The screen sends the LC line.
    by_line = filters | {"line": str(split["lines"][0].pk)}
    # The same LC.
    assert "1,408,800" in str(table_of(client_for(split["users"][0]), "/api/exports/pack", by_line)[1])


def test_given_lc_does_not_move_with_its_vessel(split):
    """An LC the bank has keeps its line and vessel when the trade changes (D32)."""
    # The bank has the first one.
    LCLine.objects.filter(pk=split["lines"][0].pk).update(given_on=timezone.localdate())
    # Its LC.
    LCApplication.objects.filter(line=split["lines"][0]).update(status="given")
    # The trade changes.
    split["trade"].price_per_mt = 1200
    # Saved.
    split["trade"].save()
    # The lines follow.
    trade_changed(split["trade"], None)
    # Old value at the bank, new value on the open one.
    assert [(item["state"], item["amount"]) for item in live_packs(split)] == [
        ("given", 1408800.0),
        ("draft", 960000.0),
    ]
    # The go-ahead of the open line no longer fits its value.
    assert ready(split["trade"]) == [f"The finance go-ahead is missing for {split['lines'][1]}."]
