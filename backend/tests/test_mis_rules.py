"""Module: tests / what the consolidated MIS view counts and shows.
One row per approved bank line, dates only while a step is approved, the TC as the source until the
contract is confirmed, the commodity and supplier of the masters, the measures and the filters.
Every value is made up.
Scope: BRD S6-A01..S6-A04, S6-F02..S6-F06, S6-F17, S6-W05, S6-M01; defaults Q15, Q-S6-A02-1, Q-S6-F04-1,
       Q-S6-F05-1, Q-S6-F17-1, Q-S6-M02-1, Q-S6-W05-1
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.audit import record_action
from apps.core.roles import Role
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.lc.models import LCApplication
from apps.mailbox.models import InboundEmail
from apps.masters.models import Bank, Commodity, Supplier, Vessel
from apps.reports.mis import all_rows
from apps.trades.models import ReconciliationLine, SalesContract, TradeConfirmation
from apps.vessels.models import VesselEvent, VesselNomination
from tests.helpers import client_for
from tests.mis_helpers import contract_for, lc_for, line_for, reading, table_of, trade_with


@pytest.fixture
def media(settings, tmp_path):
    """Generated files go under the temp folder."""
    # Folder.
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def banks(db):
    """Two made-up banks."""
    # Both.
    return [Bank.objects.create(name=f"Test Bank {x}", swift_code=f"TEST{x}XXX") for x in "PQ"]


@pytest.fixture
def treasury(make_user):
    """A client that may see funding codes and costs."""
    # Treasury user.
    return client_for(make_user(Role.TREASURY))


def rows_of(client, **filters) -> list[dict]:
    """The MIS rows for some filters."""
    # One GET.
    answer = client.get("/api/mis", filters)
    # Accepted.
    assert answer.status_code == 200, answer.json()
    # Rows.
    return answer.json()["rows"]


def test_one_row_per_approved_line_merged_with_its_lc(banks, treasury):
    """A line with no LC and a line with one both give a row; a switched off or empty line gives none."""
    # Trade with two used lines.
    trade = trade_with()
    # The first has an LC for a smaller quantity.
    first = line_for(trade, banks[0], 1000, funding_code="FC-P")
    # LC of the first line.
    lc_for(trade, banks[0], allocation=first, quantity_mt=900, funding_code="FC-P", confirmation_pct=0.5)
    # No LC yet for the second.
    line_for(trade, banks[1], 500, funding_code="FC-Q")
    # An empty line, and one that was taken off.
    empty = Bank.objects.create(name="Test Bank R", swift_code="TESTRXXX")
    # Quantity zero.
    line_for(trade, empty, 0)
    # Not active.
    gone = Bank.objects.create(name="Test Bank S", swift_code="TESTSXXX")
    # Taken off.
    BankAllocation.objects.create(
        request=FinancingRequest.objects.get(), bank=gone, allocated_mt=10, active=False
    )
    # Bank, quantity, code and status per row.
    found = [(r["bank"], r["allocatedMt"], r["fundingCode"], r["lcStatus"]) for r in rows_of(treasury)]
    # Two rows, with the allocated quantity.
    assert found == [
        (str(banks[0].pk), 1000.0, "FC-P", "Approved"),
        (str(banks[1].pk), 500.0, "FC-Q", None),
    ]


@pytest.mark.parametrize("status", ["onHold", "cancelled"])
def test_parked_drafts_give_no_values(banks, treasury, status):
    """A draft on hold or cancelled gives neither a row nor its old bank, quantity, code or amount."""
    # Only a parked draft of an old bank.
    old = trade_with()
    # Parked.
    lc_for(old, banks[1], status, funding_code="OLD", confirmation_pct=9)
    # A trade whose line has a parked draft.
    trade = trade_with()
    # New terms on the line.
    line = line_for(trade, banks[0], 700, funding_code="NEW", confirmation_cost_pct=0.4)
    # Old terms on the parked draft.
    lc_for(trade, banks[0], status, allocation=line, funding_code="OLD", confirmation_pct=9)
    # Keys to compare.
    keys = ("tradeId", "bank", "allocatedMt", "fundingCode", "confPct", "lcAmountUsd", "lcStatus")
    # Rows, newest trade first.
    found = [tuple(row[key] for key in keys) for row in rows_of(treasury)]
    # Line values only, and one empty row.
    assert found == [
        (str(trade.pk), str(banks[0].pk), 700.0, "NEW", 0.4, None, None),
        (str(old.pk), None, None, None, None, None, None),
    ]


def test_issued_lc_stands_while_the_allocation_is_open_again(banks, treasury):
    """An issued LC keeps its row after its allocation was reopened, and counts once."""
    # Allocation no longer approved.
    trade = trade_with()
    # Its line.
    line = line_for(trade, banks[0])
    # Open again.
    FinancingRequest.objects.update(status="allocation")
    # Issued before.
    lc_for(trade, banks[0], "issued", allocation=line, lc_number="TEST-LC-1")
    # One row.
    assert [(r["lcNo"], r["lcStatus"]) for r in rows_of(treasury)] == [("TEST-LC-1", "Issued")]


def dates_shown(client) -> list[bool]:
    """Whether the TC, contract, vessel and LC submitted dates of the one row are shown."""
    # Dates.
    dates = rows_of(client)[0]["dates"]
    # Four stamps.
    return [bool(dates[key]) for key in ("tcConfirmed", "contractConfirmed", "vesselApproved", "lcSubmitted")]


def test_dates_show_only_while_the_step_is_approved(banks, treasury, make_user):
    """After a reopen the dates of steps 1 to 3 are empty; a returned draft has no submitted date."""
    # Approved trade.
    trade = trade_with()
    # Contract.
    contract_for(trade)
    # Submitted LC on a line, which makes the approved vessel.
    lc_for(trade, banks[0], "submitted", allocation=line_for(trade, banks[0]), submitted_at=timezone.now())
    # Approvals in the audit trail.
    for note in ("trade confirmation", "sales contract", "vessel and compliance"):
        # One row each.
        record_action(make_user(Role.TRADE), "CMD_approveStep", trade, f"Approved {note}")
    # All there.
    assert dates_shown(treasury) == [True] * 4
    # Contract reopened.
    SalesContract.objects.update(status="pending")
    # Vessel reopened.
    VesselNomination.objects.update(status="pending")
    # Draft returned; the submit time stays stored.
    LCApplication.objects.update(status="draft")
    # Only the TC still stands.
    assert dates_shown(treasury) == [True, False, False, False]
    # TC reopened.
    TradeConfirmation.objects.update(status="pending")
    # Contract confirmed again.
    SalesContract.objects.update(status="confirmed")
    # The other way round.
    assert dates_shown(treasury) == [False, True, False, False]


def test_export_has_the_nine_dates_and_both_commodity_names(banks, treasury, media):
    """The MIS Excel file has every date of the screen, the master name and the name as written."""
    # Master record chosen by the user.
    oil = Commodity.objects.create(hs_code="15071000", description="Soybean Oil, crude")
    # Trade.
    trade_with(commodity="CDSBO", commodity_master=oil)
    # File.
    header, rows = table_of(treasury, "/api/exports/mis", {})
    # Last nine columns, as on screen.
    assert header[-9:] == (
        "TC received",
        "TC confirmed",
        "Contract confirmed",
        "Vessel approved",
        "Allocation approved",
        "LC draft submitted",
        "LC draft approved",
        "LC sent to bank",
        "LC issued",
    )
    # Both names.
    at = header.index("Commodity in the master")
    # Side by side.
    assert header[at + 1] == "Commodity as written" and rows[0][at : at + 2] == (oil.description, "CDSBO")
    # The same on screen.
    row = rows_of(treasury)[0]
    # Two keys.
    assert (row["commodityMaster"], row["commodity"]) == (oil.description, "CDSBO")


def test_quantity_and_price_come_from_the_tc_until_the_contract_is_confirmed(treasury, db):
    """A reopened contract shows the TC values again, not the contract's."""
    # Contract values on the trade, other values in the TC.
    trade = trade_with(
        {"quantity": "5,000 MT", "price": "USD 1,174.00 PMT"},
        quantity_mt=5100,
        price_per_mt=1180,
        contract_reference="TST-SC-1",
    )
    # Contract confirmed.
    contract = contract_for(trade)
    # Contract values.
    row = rows_of(treasury)[0]
    # From the contract.
    assert (row["qtyMt"], row["priceUsd"], row["fromTc"]) == (5100.0, 1180.0, False)
    # With its reference.
    assert row["contractNo"] == "TST-SC-1"
    # Reopened.
    SalesContract.objects.filter(pk=contract.pk).update(status="pending")
    # TC values.
    row = rows_of(treasury)[0]
    # From the TC.
    assert (row["qtyMt"], row["priceUsd"], row["fromTc"]) == (5000.0, 1174.0, True)
    # No reference of a contract that is not confirmed.
    assert row["contractNo"] is None


def test_sellers_are_grouped_by_the_master_record(treasury, db):
    """Two spellings of one linked seller are one line; a seller not in the master is flagged."""
    # Master record.
    seller = Supplier.objects.create(name="Test Seller SA")
    # Two trades with different spellings, both linked.
    for name in ("Test Seller SA", "TEST SELLER"):
        # Linked.
        trade_with(supplier=seller, seller_name=name)
    # A seller with a comma in its name, not in the master.
    trade_with(seller_name="Other Oils, Inc")
    # Statistics.
    found = treasury.get("/api/mis").json()["suppliers"]
    # One line each.
    assert [(s["supplier"], s["supplierId"], s["supplierInMaster"]) for s in found] == [
        ("Other Oils, Inc", None, False),
        ("Test Seller SA", str(seller.pk), True),
    ]


def test_on_time_uses_the_first_loading_when_there_is_no_etd(treasury, db):
    """Without an ETD the earliest loading event decides; a discharge event does not."""
    # Last day of shipment.
    last = date(2026, 1, 31)
    # A trade that loaded on the last day, and one a day later.
    nominations = [
        VesselNomination.objects.create(
            trade=trade_with(shipment_to=last), vessel_name="MT TEST", status="approved"
        )
        for _ in range(2)
    ]
    # A discharge before, the first loading at noon, and a later one: kind and day.
    for kind, day in (("discharge", 26), ("loading", 31), ("loading", 33)):
        # One event per vessel, the second vessel a day later.
        for later, nomination in enumerate(nominations):
            # Time.
            at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC) + timedelta(days=day - 1 + later)
            # Event.
            VesselEvent.objects.create(nomination=nomination, kind=kind, event_at=at)
    # Both trades have the same seller.
    stat = treasury.get("/api/mis").json()["suppliers"][0]
    # One each.
    assert (stat["onTime"], stat["delayed"]) == (1, 1)


def test_measures_count_every_reading_and_confirmed_contracts_only(banks, treasury):
    """The edited share covers vessel and quote readings; open contracts give no variance."""
    # TC with two fields, one edited.
    trade = trade_with({"quantity": "5 MT", "price": "USD 1"})
    # One of the two edited.
    TradeConfirmation.objects.update(
        extraction=reading("trade_confirmation", {"quantity": "5 MT", "price": "USD 1"}, ("price",))
    )
    # Quote with two read fields; Treasury changed one and typed a remark.
    line_for(
        trade,
        banks[0],
        extraction=reading("bank_quote", {"funding_code": "FC", "tenor_days": "90"}),
        edits={"fundingCode": {}, "remarks": {}},
    )
    # Vessel with one field, edited.
    VesselNomination.objects.update(extraction=reading("vessel_nomination", {"eta": "2026-01-01"}, ("eta",)))
    # Open contract with a difference.
    contract = contract_for(trade, "pending")
    # The difference.
    ReconciliationLine.objects.create(contract=contract, label="Price", outcome="variance")
    # Measures.
    found = treasury.get("/api/mis").json()["measures"]
    # Three of five fields; no confirmed contract yet.
    assert (found["editedSharePct"], found["variancesPerTrade"]) == (60.0, None)
    # Confirmed.
    SalesContract.objects.update(status="confirmed")
    # One difference per contract.
    assert treasury.get("/api/mis").json()["measures"]["variancesPerTrade"] == 1.0


def test_unlinked_emails_count_every_type_whatever_the_filter(treasury, db):
    """An email of type other counts; one marked not relevant does not; the filter changes nothing."""
    # Type other that the reader ignored, and one a user marked not relevant.
    for number, marked in enumerate((False, True)):
        # One email.
        InboundEmail.objects.create(
            graph_message_id=f"m{number}", sender="ops@broker.example", received_at=timezone.now(),
            kind="other", status="ignored", not_relevant=marked,
        )  # fmt: skip
    # With a filter that matches no trade.
    found = treasury.get("/api/mis", {"stage": "Vessel"}).json()["measures"]
    # Counted, and the answer says what it covers.
    assert found["unlinkedEmails"] == 1
    # Plain words.
    assert found["unlinkedEmailsScope"] == "all emails, not only the filtered trades"


def test_vessel_filter_is_the_exact_name(banks, treasury):
    """Case, spaces and a leading MT or MV do not matter; a part of a name does not match."""
    # Vessel MT TEST STAR.
    line_for(trade_with(), banks[0])
    # Rows per filter value.
    found = [len(rows_of(treasury, vessel=name)) for name in ("test star", "MV TestStar", "TEST", "STAR")]
    # Whole names only.
    assert found == [1, 1, 0, 0]


def test_filter_choices_come_from_the_masters_and_the_rows(banks, treasury):
    """A seller and a vessel that are not in the masters can be chosen, and their filter finds them."""
    # In the masters, used by no trade.
    known = Supplier.objects.create(name="Alpha Test Oils")
    # Vessel.
    Vessel.objects.create(name="Alpha Star", imo_number="1234567")
    # Vessel MT TEST STAR and seller Test Seller SA, only on a trade.
    line_for(trade_with(), banks[0])
    # Choices stay the same with a filter that matches nothing.
    found = treasury.get("/api/mis", {"stage": "Contract"}).json()["choices"]
    # Master id, else the name.
    assert found["suppliers"] == [
        {"value": str(known.pk), "label": "Alpha Test Oils", "inMaster": True},
        {"value": "Test Seller SA", "label": "Test Seller SA", "inMaster": False},
    ]
    # Names.
    assert [(x["value"], x["inMaster"]) for x in found["vessels"]] == [
        ("Alpha Star", True),
        ("MT TEST STAR", False),
    ]
    # Both choices find the trade.
    assert len(rows_of(treasury, supplier="Test Seller SA", vessel="MT TEST STAR")) == 1


def test_mis_queries_stay_constant_when_trades_grow(banks, treasury):
    """Five trades need as many queries as one."""

    def count() -> int:
        """Queries of one MIS view."""
        # Recorded.
        with CaptureQueriesContext(connection) as queries:
            # The view.
            treasury.get("/api/mis")
        # Number.
        return len(queries)

    def grow() -> None:
        """One more trade with every kind of record."""
        # Trade with a TC reading.
        trade = trade_with({"quantity": "5 MT", "price": "USD 1"})
        # Contract.
        contract_for(trade)
        # Line with a quote, and its LC.
        lc_for(trade, banks[0], allocation=line_for(trade, banks[0], funding_code="FC"))

    # One trade.
    grow()
    # Its queries.
    one = count()
    # Four more.
    for _ in range(4):
        # Grown.
        grow()
    # The same number.
    assert count() == one and len(all_rows({})) == 5 and BankQuote.objects.count() == 5
