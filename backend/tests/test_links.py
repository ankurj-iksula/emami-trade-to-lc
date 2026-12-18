"""Module: tests / which trade a document belongs to, and correcting it by hand.
The contract number comes first, then the TC number as a whole word, and only a single match links.
An emailed contract that matches nothing waits. Copies and revisions stay on their trade. A user's
correction moves the record with its values, and an approved record refuses to move. Values are made up.
Scope: BRD S1-A01, S2-A01, S3-A06, S3-F09; defaults Q1, Q3, Q5, Q-S1-A01-1, Q-S3-A06-1, Q-S3-F01-1
"""

import pytest

from apps.mailbox.models import InboundEmail
from apps.trades import links
from apps.trades.models import ReviewStatus, SalesContract, Stage, Trade, TradeConfirmation
from apps.vessels.models import VesselEvent, VesselNomination
from tests.conftest import DATA, TC_TEXT
from tests.helpers import client_for
from tests.test_mailbox_api import word_upload
from tests.test_revision_and_pick import revise

# Made-up Sales Contract body.
SC_TEXT = (DATA / "sales_contract.txt").read_text(encoding="utf-8")
# Made-up nomination; its reference is TST-SC-500.
VN_TEXT = (DATA / "vessel_nomination.txt").read_text(encoding="utf-8")
# Made-up ETA update for the same vessel.
VU_TEXT = (DATA / "vessel_update_eta.txt").read_text(encoding="utf-8")


def arrive(mail_world, subject: str, body: str) -> InboundEmail:
    """Deliver one email, read it and give its row."""
    # Into the inbox.
    mail_world["drop"](subject, body)
    # Read it.
    mail_world["intake"].poll()
    # Newest email.
    return InboundEmail.objects.order_by("-pk").first()


def patch(client, mail_id: str, body: dict):
    """Send one mail change."""
    # One PATCH.
    return client.patch(f"/api/mails/{mail_id}", body, format="json")


def row_of(client, mail_id: str) -> dict:
    """The mail row the screens get."""
    # From the list.
    return next(row for row in client.get("/api/mails").json() if row["id"] == mail_id)


@pytest.fixture
def two_trades(db):
    """Two trades at Step 3, with different contract numbers."""
    # First and second.
    return [
        Trade.objects.create(stage=Stage.VESSEL, tc_reference=f"TST-{n}", contract_reference=f"TST-SC-{n}")
        for n in (500, 600)
    ]


def test_number_is_matched_as_a_whole_word():
    """A number inside a longer number is not a match."""
    # Named.
    assert links.names_number("TC-1", ["Contract for TC-1, August"])
    # Longer numbers.
    assert not links.names_number("TC-1", ["TC-12", "TC-1-A", "520/TC-1", "xTC-1"])


def test_tc_number_links_only_a_single_trade(db):
    """Two trades named in one text give no link."""
    # Two trades.
    first = Trade.objects.create(tc_reference="TC-1")
    # Its number starts the same way.
    Trade.objects.create(tc_reference="TC-12")
    # Only the exact one.
    assert links.trade_by_tc(["About TC-1"]) == first
    # Both named: nobody is picked.
    assert links.trade_by_tc(["About TC-1 and TC-12"]) is None


def test_emailed_contract_without_a_match_waits(new_trade, api, mail_world):
    """An emailed contract that names no trade makes no trade; a user links it and it becomes the contract."""
    # No number of any trade.
    email = arrive(mail_world, "Sales contract ALPHA-520-77", SC_TEXT)
    # Waits.
    assert (Trade.objects.count(), SalesContract.objects.count(), email.trade_id) == (1, 0, None)
    # Linked by hand.
    answer = patch(api[0], f"in-{email.pk}", {"trade": str(new_trade.pk)})
    # On the trade, with its contract.
    assert (answer.status_code, answer.json()["trade"]) == (200, str(new_trade.pk))
    # The record exists.
    assert SalesContract.objects.get().trade_id == new_trade.pk


def test_contract_number_comes_before_the_tc_number(db, mail_world):
    """A contract whose number is on one trade links there, although the subject names another TC."""
    # One trade knows the contract number.
    known = Trade.objects.create(stage=Stage.CONTRACT, tc_reference="TC-A", contract_reference="ALPHA-520-77")
    # Another is named in the subject.
    Trade.objects.create(stage=Stage.CONTRACT, tc_reference="TC-B")
    # Arrives.
    email = arrive(mail_world, "Sales contract for TC-B", SC_TEXT)
    # The contract number wins.
    assert email.trade_id == known.pk


def test_revised_contract_with_only_its_number_is_held(new_trade, mail_world):
    """A changed contract that gives only the contract number waits on its trade and starts no other."""
    # First contract, linked by the TC number.
    arrive(mail_world, "Sales contract ALPHA-520-77 / TST-TC-001", SC_TEXT)
    # Changed one, without the TC number.
    email = arrive(mail_world, "Revised sales contract", SC_TEXT.replace("1,174.00", "1,180.00"))
    # Fresh copy.
    new_trade.refresh_from_db()
    # Held, linked, and no second trade.
    assert (Trade.objects.count(), email.trade_id) == (1, new_trade.pk)
    # One contract note.
    assert [note["kind"] for note in new_trade.step_notes["revisions"]] == ["contract"]


def test_new_contract_after_a_rejected_one_keeps_the_old_record(new_trade, mail_world):
    """A contract after a rejected one waits for a decision; the rejected record stays."""
    # First contract.
    arrive(mail_world, "Sales contract ALPHA-520-77 / TST-TC-001", SC_TEXT)
    # Rejected.
    SalesContract.objects.update(status=ReviewStatus.REJECTED)
    # Its record.
    before = SalesContract.objects.get().pk
    # A new one.
    arrive(mail_world, "Sales contract ALPHA-520-77 / TST-TC-001", SC_TEXT.replace("1,174", "1,180"))
    # Same record, and the new one waits.
    new_trade.refresh_from_db()
    # Nothing was deleted.
    assert (SalesContract.objects.get().pk, len(new_trade.step_notes["revisions"])) == (before, 1)


def test_every_waiting_revision_gets_its_own_decision(new_trade, api, mail_world):
    """A second revised TC does not replace the first; each is decided in turn."""
    # Two different revisions.
    for amount in ("6,000 MT", "7,000 MT"):
        # One email each.
        arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT.replace("5,000 MT", amount))
    # The oldest is shown, with the count.
    shown = api[0].get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"]
    # Two wait.
    assert (shown["waiting"], shown["kind"]) == (2, "tc")
    # Rejected.
    assert revise(api[0], new_trade, False, "Old terms") == 200
    # The second one is now shown.
    after = api[0].get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"]
    # Another reading, the last one.
    assert (after["waiting"], after["reading"] != shown["reading"]) == (1, True)


def test_decision_on_a_revision_no_longer_waiting_is_refused(new_trade, api, mail_world):
    """A decision names the revision the user saw; when it is gone the decision is refused."""
    # One revision.
    arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT.replace("5,000 MT", "6,000 MT"))
    # Another reading id.
    body = {"type": "decideRevision", "accept": True, "reason": "x", "reading": 999999}
    # Refused, and it still waits.
    assert api[0].post(f"/api/trades/{new_trade.pk}/actions", body, format="json").status_code == 409
    # Still there.
    assert api[0].get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"]["waiting"] == 1


def test_copy_of_a_tc_is_linked_and_marked(new_trade, api, mail_world):
    """The same TC again is linked to its trade and says which email it repeats, also after an edit."""
    # First email.
    first = InboundEmail.objects.get()
    # The user corrects a value; the copy is still a copy.
    edit = {"type": "editField", "key": "quantity", "value": "4000 MT"}
    # Saved.
    api[0].post(f"/api/trades/{new_trade.pk}/actions", edit, format="json")
    # Same TC again.
    email = arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT)
    # The row.
    row = row_of(api[0], f"in-{email.pk}")
    # Linked and marked.
    assert (row["trade"], row["duplicateOf"]) == (str(new_trade.pk), f"in-{first.pk}")
    # No revision was made of it.
    assert api[0].get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"] is None


def test_repeated_number_after_a_rejection_makes_no_second_trade(new_trade, mail_world):
    """A TC with a known number never makes a second trade, also when the first TC was rejected."""
    # Rejected.
    TradeConfirmation.objects.update(status=ReviewStatus.REJECTED)
    # A corrected TC.
    arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT.replace("5,000 MT", "6,000 MT"))
    # Still one trade.
    assert Trade.objects.count() == 1


def test_nomination_linked_by_hand_reuses_its_record(two_trades, api, mail_world):
    """Linking an unlinked nomination uses the record it made on arrival; moving it keeps one record."""
    # An unknown contract reference.
    email = arrive(mail_world, "Vessel nomination", VN_TEXT.replace("TST-SC-500", "OTHER-1"))
    # Waits without a trade.
    assert VesselNomination.objects.get().trade_id is None
    # Linked to the first trade, then corrected to the second.
    for trade in two_trades:
        # One change each.
        assert patch(api[0], f"in-{email.pk}", {"trade": str(trade.pk)}).status_code == 200
        # One record, on the chosen trade.
        assert VesselNomination.objects.get().trade_id == trade.pk


def test_approved_nomination_does_not_move(two_trades, api, mail_world):
    """A vessel that is already approved refuses a new link."""
    # Links by its reference.
    email = arrive(mail_world, "Vessel nomination", VN_TEXT)
    # Approved.
    VesselNomination.objects.update(status=VesselNomination.Status.APPROVED)
    # Refused.
    assert patch(api[0], f"in-{email.pk}", {"trade": str(two_trades[1].pk)}).status_code == 409
    # Stays.
    assert VesselNomination.objects.get().trade_id == two_trades[0].pk


def both_with_the_vessel(two_trades, mail_world) -> None:
    """Put the same made-up vessel on both trades."""
    # One nomination per trade.
    for number in (500, 600):
        # Its contract reference.
        arrive(mail_world, "Vessel nomination", VN_TEXT.replace("TST-SC-500", f"TST-SC-{number}"))


def test_vessel_update_offers_the_trades_and_reaches_the_chosen_one(two_trades, api, mail_world):
    """An ETA update for a vessel on two trades waits with both as choices; the choice gets the ETA."""
    # Same vessel twice.
    both_with_the_vessel(two_trades, mail_world)
    # Which trade is not known.
    email = arrive(mail_world, "ETA update", VU_TEXT)
    # Both are offered.
    row = row_of(api[0], f"in-{email.pk}")
    # No link yet.
    assert (row["trade"], set(row["candidates"])) == (None, {str(trade.pk) for trade in two_trades})
    # The user picks the second.
    patch(api[0], f"in-{email.pk}", {"trade": str(two_trades[1].pk)})
    # ETA of each trade.
    etas = [VesselNomination.objects.get(trade=trade).eta.date().isoformat() for trade in two_trades]
    # Only the chosen one changed.
    assert etas == ["2025-09-20", "2025-09-25"]


def test_moved_vessel_update_gives_the_old_eta_back(two_trades, api, mail_world):
    """Moving an update to another trade takes its ETA off the first one."""
    # Same vessel twice.
    both_with_the_vessel(two_trades, mail_world)
    # An update.
    email = arrive(mail_world, "ETA update", VU_TEXT)
    # First one trade, then the other.
    for trade in (two_trades[1], two_trades[0]):
        # One change each.
        assert patch(api[0], f"in-{email.pk}", {"trade": str(trade.pk)}).status_code == 200
    # ETA of each trade.
    etas = [VesselNomination.objects.get(trade=trade).eta.date().isoformat() for trade in two_trades]
    # Moved, with one event made from the email.
    assert etas == ["2025-09-25", "2025-09-20"] and VesselEvent.objects.exclude(extraction=None).count() == 1


def test_closed_voyage_is_not_offered(two_trades, api, mail_world):
    """A closed voyage is no candidate, so the update links to the open one by itself."""
    # Same vessel twice.
    both_with_the_vessel(two_trades, mail_world)
    # The first voyage is over.
    first = VesselNomination.objects.get(trade=two_trades[0])
    # Closed.
    first.voyage_closed_at = first.created_at
    # Save.
    first.save()
    # The only open one gets it.
    assert arrive(mail_world, "ETA update", VU_TEXT).trade_id == two_trades[1].pk


def test_q88_type_is_accepted(two_trades, api, mail_world):
    """A user can set the type Q88; the email is read as the nomination that holds those fields."""
    # An email the system did not recognise.
    email = arrive(mail_world, "Papers", "Hello, see below.\n" + VN_TEXT.replace("Vessel Nomination\n", ""))
    # Type set by hand.
    answer = patch(api[0], f"in-{email.pk}", {"type": "q88"})
    # Read and linked by its reference.
    assert (answer.status_code, answer.json()["trade"]) == (200, str(two_trades[0].pk))


def test_uploaded_file_can_be_linked_and_marked(two_trades, api, mail_world):
    """A nomination uploaded without a trade can be linked and marked as not relevant like an email."""
    # No known reference.
    form = {
        "file": word_upload("q88.docx", VN_TEXT.replace("TST-SC-500", "OTHER-1")),
        "kind": "vessel_nomination",
    }
    # Uploaded.
    mail_id = api[0].post("/api/uploads", form, format="multipart").json()["id"]
    # Linked by hand.
    assert patch(api[0], mail_id, {"trade": str(two_trades[0].pk)}).json()["trade"] == str(two_trades[0].pk)
    # Marked.
    assert patch(api[0], mail_id, {"notRelevant": True}).json()["notRelevant"] is True
    # A user without rights is refused.
    assert patch(client_for(None), mail_id, {"notRelevant": False}).status_code == 401
