"""Module: tests / findings of the second review, steps 1, 2, 5 and 6.
Rejected and contract-only trades, revised contracts, approval by pack, removed banks, LC rights, MIS
rows, the mail list and the steps that fill older records. Every value is made up.
Scope: defaults Q1, Q10, Q-S1-F02-1, Q-S5-A08-1, Q-S6-A06-1, Q-S6-F17-1, Q-S6-M01-1
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

import importlib
from datetime import UTC, date, datetime, timedelta

import pytest
from django.apps import apps as registry
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.errors import UpstreamFailed
from apps.core.models import AuditEntry
from apps.core.roles import Role
from apps.extraction.models import Extraction
from apps.financing.models import BankAllocation, FinancingRequest
from apps.lc.models import LCApplication
from apps.mailbox.mails import all_mails
from apps.mailbox.models import Attachment, InboundEmail
from apps.masters.models import Commodity, Supplier
from apps.reports.facts import discharged_of, trade_parts
from apps.trades import steps
from apps.trades.apply import apply_values
from apps.trades.models import SalesContract, Stage, Trade, TradeConfirmation
from apps.vessels.models import VesselEvent, VesselNomination
from tests.conftest import DATA
from tests.helpers import client_for, contract_of
from tests.test_step_5 import act, complete, done, world  # noqa: F401 - shared fixture


def send(client, trade, body: dict):
    """One command through a signed-in client."""
    # One POST.
    return client.post(f"/api/trades/{trade.pk}/actions", body, format="json")


def test_rejected_tc_sent_again_can_be_taken_up(new_trade, api, mail_world):
    """The same TC after a rejection waits for a decision; accepting it opens the review again."""
    # Rejected by mistake.
    send(api[0], new_trade, {"type": "rejectStep", "step": 1, "reason": "Mistake"})
    # The broker sends it again.
    mail_world["drop"]("Again", (DATA / "trade_confirmation.txt").read_text())
    # Read.
    mail_world["intake"].poll()
    # Still one trade.
    assert Trade.objects.count() == 1
    # Accepted.
    answer = send(api[0], new_trade, {"type": "decideRevision", "accept": True, "reason": "Right after all"})
    # Open for review.
    assert answer.status_code == 200 and TradeConfirmation.objects.get().status == "pending"


@pytest.fixture
def contract_only(db):
    """A trade at Step 2 that started from a contract, with every line approved."""
    # The trade.
    trade = Trade.objects.create(stage=Stage.CONTRACT)
    # Its contract.
    contract_of(trade, {"contractNo": "SC-1", "commodity": "Test oil"}).fields.update(review="approved")
    # No TC.
    SalesContract.objects.update(source="manual")
    # Open for review.
    Extraction.objects.update(status="ready")
    # The trade, read again.
    return Trade.objects.get(pk=trade.pk)


def test_contract_only_trade_chooses_its_commodity_in_step_2(contract_only, api):
    """Without a TC the commodity is chosen on the contract, and Step 2 waits for it."""
    # Not chosen.
    waiting = send(api[0], contract_only, {"type": "approveStep", "step": 2})
    # Said so.
    assert "commodity master" in waiting.json()["detail"]
    # The master record.
    record = Commodity.objects.create(hs_code="1", description="Test oil, crude")
    # Shown as the last contract term, with the suggestion.
    row = api[0].get(f"/api/trades/{contract_only.pk}").json()["contractFields"][-1]
    # Suggested, not chosen.
    assert (row["key"], row["value"], row["raw"]) == ("commodityMaster", "", str(record.pk))
    # Chosen.
    body = {"type": "editField", "doc": "contract", "key": "commodityMaster", "value": str(record.pk)}
    # Saved.
    assert send(api[0], contract_only, body).status_code == 200
    # Approved.
    assert send(api[0], contract_only, {"type": "approveStep", "step": 2}).status_code == 200


def test_contract_only_trade_has_no_step_1_to_reopen(contract_only, api):
    """Reopening Step 1 is refused, so the trade is never locked there."""
    # Asked for.
    answer = send(api[0], contract_only, {"type": "reopenStep", "step": 1, "reason": "Check"})
    # Refused, and still at Step 2.
    assert answer.status_code == 409 and Trade.objects.get().stage == Stage.CONTRACT


def test_picking_the_pdf_value_takes_back_a_typed_one(new_trade, api):
    """The PDF value is the one used after it is picked."""
    # A field where the email says something else, with a typed value.
    field = new_trade.confirmation.extraction.fields.get(key="quantity")
    # Both set.
    field.body_value, field.edited_value, field.review = "6,000 MT", "7,000 MT", "edited"
    # Saved.
    field.save()
    # PDF picked.
    send(api[0], new_trade, {"type": "pickValue", "key": "quantity", "from": "pdf"})
    # As in the PDF.
    field.refresh_from_db()
    # Not the typed one.
    assert field.final_value == field.extracted_value


def test_revised_contract_leaves_nothing_of_the_old_one(db):
    """A new seller gets its own supplier link, and a tolerance that is gone does not stay."""
    # Two suppliers.
    old, new = (Supplier.objects.create(name=name) for name in ("Old Seller Ltd", "New House Ltd"))
    # A trade from the old contract.
    trade = Trade(supplier=old, seller_name="Old Seller Ltd", tolerance="5%", quantity_mt=1000)
    # The new contract; the TC still gives the origin.
    apply_values(trade, {"origin": "Testland"}, {"seller": "New House Ltd", "quantity": "2,000 MT"})
    # New link, no tolerance, TC value kept.
    assert (trade.supplier, trade.tolerance, trade.quantity_mt, trade.origin) == (new, "", 2000, "Testland")
    # A link a user made for a seller stays for that seller.
    trade.supplier = old
    # Same seller, written another way.
    assert apply_values(trade, {"seller": "NEW HOUSE LTD."}).supplier == old


def test_two_users_approve_each_others_pack(world):
    """Who prepared one bank's pack may approve another bank's pack, never the own one."""
    # Users, trade and banks.
    (first, second), trade, (alpha, beta) = world["users"], world["trade"], world["banks"]
    # Drafts.
    done(first, trade, {"type": "createLc"})
    # One each.
    complete(first, trade, alpha)
    # The other.
    complete(second, trade, beta)
    # The own pack is refused.
    own = act(first, trade, {"type": "approvePack", "bank": str(alpha.pk)})
    # With the reason.
    assert own.json()["code"] == "SAME_USER"
    # The other one's pack.
    assert act(first, trade, {"type": "approvePack", "bank": str(beta.pk)}).status_code == 200


def test_long_clause_is_audited_to_its_end(world):
    """A 46A text of 6,500 characters can be edited, and a change of its last letter is visible."""
    # User, trade and bank.
    user, trade, bank = world["users"][0], world["trade"], world["banks"][0]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # Two texts that differ at the end.
    for text in ("D" * 6500, "D" * 6499 + "E"):
        # Typed.
        done(user, trade, {"type": "editSwift", "bank": str(bank.pk), "key": "documents", "value": text})
    # Last change.
    row = AuditEntry.objects.filter(action="CMD_editSwift").order_by("-pk").first()
    # Both ends.
    assert (row.old_value[-1], row.new_value[-1], len(row.new_value)) == ("D", "E", 6500)


def test_remake_after_a_bank_was_taken_off(world):
    """The draft of a removed bank is cancelled although no new draft is needed."""
    # User, trade and banks.
    user, trade, (alpha, beta) = world["users"][0], world["trade"], world["banks"]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # On hold.
    steps.undo_from(trade, 4, user)
    # Bank Beta taken off, approved again.
    BankAllocation.objects.filter(bank=beta).update(active=False)
    # Allocation approved.
    FinancingRequest.objects.update(status="approved")
    # Step 5 open.
    Trade.objects.filter(pk=trade.pk).update(stage="lc")
    # Alpha's draft is with the bank already and Beta's is not.
    done(user, trade, {"type": "remakeLc", "reason": "Beta declined"})
    # Alpha has one live draft, Beta none.
    live = LCApplication.objects.exclude(status="cancelled").values_list("bank", flat=True)
    # Checked.
    assert list(live) == [alpha.pk]


def test_remake_with_no_draft_to_make(world, monkeypatch):
    """When only a removed bank's draft is on hold, remakeLc cancels it and makes nothing."""
    # User, trade and the bank that goes.
    user, trade, beta = world["users"][0], world["trade"], world["banks"][1]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # Beta's is on hold, Alpha's goes on.
    LCApplication.objects.filter(bank=beta).update(status="onHold")
    # Beta taken off.
    BankAllocation.objects.filter(bank=beta).update(active=False)
    # Made again.
    done(user, trade, {"type": "remakeLc", "reason": "Beta declined"})
    # Cancelled, and nothing new.
    assert sorted(LCApplication.objects.values_list("status", flat=True)) == ["cancelled", "draft"]


def test_treasury_sees_no_lc_pack(world, make_user):
    """The trade screen follows the rule of the LC list."""
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # Treasury.
    client = client_for(make_user(Role.TREASURY))
    # Refused on the list, empty on the trade.
    assert client.get("/api/lcs").status_code == 403
    # No pack.
    assert client.get(f"/api/trades/{world['trade'].pk}").json()["packs"] == []


def email_at(day: datetime, **columns) -> InboundEmail:
    """One received email."""
    # Unique id from its time and kind.
    key = f"{day.isoformat()}{columns}"
    # Stored.
    return InboundEmail.objects.create(
        graph_message_id=key, sender="a@example.com", subject="S", received_at=day, **columns
    )


def test_quote_that_could_not_be_read_stays_hidden(make_user, settings, tmp_path):
    """A bank quote whose reading failed opens for Treasury only, its file included."""
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path
    # Failed quote.
    email = email_at(datetime(2026, 1, 1, tzinfo=UTC), kind="bank_quote", status="failed", body_text="FC-1")
    # With a file.
    file = Attachment.objects.create(email=email, filename="q.pdf", blob_path="x", sha256="0")
    # Trade user.
    client = client_for(make_user(Role.TRADE))
    # Both hidden.
    assert [client.get(f"/api/files/{i}").status_code for i in (f"eml-{email.pk}", f"att-{file.pk}")] == [
        404
    ] * 2


def test_old_email_without_a_trade_stays_in_the_list(db):
    """An unlinked email older than the newest 300 is still shown; one marked not relevant is not."""
    # First day.
    start = datetime(2025, 1, 1, tzinfo=UTC)
    # Waiting, and not relevant.
    waiting, other = email_at(start), email_at(start, not_relevant=True, kind="other")
    # A trade.
    trade = Trade.objects.create()
    # 300 newer linked emails.
    for day in range(1, 301):
        # One each day.
        email_at(start + timedelta(days=day), trade=trade)
    # Listed ids.
    ids = {row["id"] for row in all_mails()}
    # Only the one that waits.
    assert f"in-{waiting.pk}" in ids and f"in-{other.pk}" not in ids


def queries(client, url: str) -> int:
    """How many queries one page needs."""
    # Counted.
    with CaptureQueriesContext(connection) as seen:
        # One call.
        assert client.get(url).status_code == 200
    # Number.
    return len(seen)


def add_rows(numbers) -> None:
    """Trades with a vessel, and vessel emails that wait for a trade."""
    # Each number.
    for number in numbers:
        # A trade.
        trade = Trade.objects.create(tc_reference=f"T{number}", stage="vessel")
        # Its vessel.
        VesselNomination.objects.create(trade=trade, vessel_name=f"V{number}")
        # An email.
        email = email_at(datetime(2026, 1, number, tzinfo=UTC), kind="vessel_update")
        # Its reading.
        Extraction.objects.create(email=email, kind="vessel_update", status="ready")


def test_lists_need_no_query_for_each_row(make_user):
    """Ten more trades and emails cost no more queries."""
    # Trade user.
    client = client_for(make_user(Role.TRADE))
    # One of each.
    add_rows([1])
    # Queries with one row.
    one = [queries(client, url) for url in ("/api/trades", "/api/mails")]
    # Ten more.
    add_rows(range(2, 12))
    # The same number.
    assert [queries(client, url) for url in ("/api/trades", "/api/mails")] == one


def test_mis_counts_approved_vessels_only(world):
    """A rejected vessel's discharge does not count; one ship on two voyages counts twice for on time."""
    # Trade with one approved vessel.
    trade = world["trade"]
    # A rejected one.
    rejected = VesselNomination.objects.create(trade=trade, vessel_name="MT BAD", status="rejected")
    # With a discharge.
    VesselEvent.objects.create(
        nomination=rejected, kind="discharge", event_at=timezone.now(), quantity_mt=777
    )
    # Left out.
    assert discharged_of([trade.pk]) == {}
    # The first voyage left in time.
    trade.nominations.filter(vessel_name="MT TEST").update(etd=datetime(2026, 1, 10, tzinfo=UTC))
    # The same ship again, too late.
    VesselNomination.objects.create(
        trade=trade, vessel_name="MT TEST", status="approved", etd=datetime(2026, 3, 1, tzinfo=UTC)
    )
    # Last shipment day.
    trade.shipment_to = date(2026, 1, 31)
    # The trade part.
    part = trade_parts([trade])[0][1]
    # One name, late.
    assert (part["vessel"], part["_onTime"]) == ("MT TEST", False)


def test_mis_never_shows_euro_as_dollars(world):
    """The price of a contract in another currency stays empty in the US dollar column."""
    # Euro contract.
    world["trade"].currency = "EUR"
    # The price column.
    assert trade_parts([world["trade"]])[0][1]["priceUsd"] is None


def upload(client, name: str, kind: str) -> int:
    """Upload a small file; gives the status code."""
    # The file.
    body = {"file": SimpleUploadedFile(name, b"made up"), "kind": kind}
    # The answer.
    return client.post("/api/uploads", body, format="multipart").status_code


def test_any_file_is_kept_except_a_program(api, mail_world):
    """A ZIP with a Q88 is stored for typing by hand; a program is refused."""
    # Both as a vessel nomination.
    assert [upload(api[0], name, "q88") for name in ("q88.zip", "q88.exe")] == [201, 422]


def test_upload_is_kept_when_the_ocr_service_fails(api, mail_world, monkeypatch):
    """A scan that cannot be read because the service is down is stored with empty fields."""

    def down(*_args):
        """The OCR service does not answer."""
        # As the real reader does.
        raise UpstreamFailed(code="OCR_FAILED", message="down")

    # Every reader.
    monkeypatch.setattr("apps.extraction.readers.DocumentReader.read", down)
    # Stored.
    assert upload(api[0], "scan.pdf", "q88") == 201
    # For typing by hand.
    assert Extraction.objects.get().reader == "unreadable"


def step_of(app: str, name: str):
    """A migration module by app and name."""
    # Imported by path, because its name starts with a number.
    return importlib.import_module(f"apps.{app}.migrations.{name}")


def test_older_clauses_go_to_their_own_list(db):
    """Copied clause lines are sorted by mark; a list changed by the admin stays."""
    # As copied by the earlier step.
    text = "46A: Invoice\n47A: Charges outside\nUnmarked"
    # Untouched, and changed.
    copied = Supplier.objects.create(name="A", standard_clauses=text, documents_46a=text)
    # Own list.
    changed = Supplier.objects.create(name="B", standard_clauses=text, documents_46a="Own")
    # The step.
    step_of("masters", "0014_sort_clauses_auto").sort_clauses(registry, None)
    # Read again.
    copied.refresh_from_db()
    # And the other.
    changed.refresh_from_db()
    # Sorted, without marks.
    assert (copied.documents_46a, copied.conditions_47a) == ("Invoice", "Charges outside\nUnmarked")
    # As it was.
    assert (changed.documents_46a, changed.conditions_47a) == ("Own", "")


def test_older_sent_packs_get_their_date_and_editors(world):
    """A pack sent before the date column existed gets its date, its sender and its editors."""
    # User, trade and the banks.
    user, trade, (alpha, beta) = world["users"][0], world["trade"], world["banks"]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # An edit.
    done(user, trade, {"type": "editSwift", "bank": str(alpha.pk), "key": "documents", "value": "D"})
    # Sent, as the older records were.
    LCApplication.objects.filter(bank=alpha).update(status="sent", editors=[], sent_at=None)
    # Its history row.
    row = AuditEntry.objects.create(
        actor=user, action="CMD_emailPack", record_type="trades.Trade", record_id=str(trade.pk),
        note=f"Emailed the LC pack for {alpha} to bank@example.com",
    )  # fmt: skip
    # The step.
    step_of("lc", "0008_fill_sent_and_editors_auto").fill_packs(registry, None)
    # Both packs.
    sent, draft = (LCApplication.objects.get(bank=bank) for bank in (alpha, beta))
    # Date, sender and editor.
    assert (sent.sent_at, sent.sent_by, sent.editors) == (row.created_at, user, [user.pk])
    # The draft was never sent.
    assert draft.sent_at is None


def test_older_vessel_events_get_their_reading(world):
    """An event made before the reading column is linked to its email's reading."""
    # An update email.
    email = email_at(datetime(2026, 1, 1, tzinfo=UTC), kind="vessel_update")
    # Its reading.
    reading = Extraction.objects.create(email=email, kind="vessel_update", status="ready")
    # The vessel.
    vessel = world["trade"].nominations.get()
    # The older event.
    event = VesselEvent.objects.create(
        nomination=vessel, kind="eta", event_at=timezone.now(), source_email=email
    )
    # The step.
    step_of("vessels", "0007_event_readings_auto").link_readings(registry, None)
    # Linked.
    event.refresh_from_db()
    # To that reading.
    assert event.extraction == reading
