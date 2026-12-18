"""Module: tests / rules of the report list, schedules, comparisons and register reports.
Only an administrator schedules, one failure never stops the others, comparisons read the screen's
pick, every report holds confirmed trades only, and costs never reach a user without the right.
Every value is made up.
Scope: BRD S6-A05..S6-A07, S6-D02, S6-D03, S6-F11, S6-F12, P-M22;
       defaults Q-S6-A06-1, Q-S6-A07-1, Q-S6-A07-2, Q-S6-M01-1
"""

import io
import logging

import pytest
from django.contrib.auth.models import User
from openpyxl import load_workbook

from apps.core.audit import Change, record_action
from apps.core.roles import Role
from apps.masters.models import Bank, Supplier
from apps.reports import catalog, schedules
from apps.reports.models import GeneratedReport, ScheduledReport
from apps.reports.schedules import run_due_reports
from tests.helpers import client_for
from tests.mis_helpers import column_of, contract_for, lc_for, line_for, reading, table_of, trade_with

# A made-up funding code and cost that must never leak.
SECRET, COST = "SECRET-FC", 0.4321
# Filters of the exports that need some.
NEEDED = {
    "mis-compare": lambda trade, bank: {"kind": "banks", "pick": [bank]},
    "allocation": lambda trade, bank: {"trade": trade},
    "pack": lambda trade, bank: {"trade": trade, "bank": bank},
}


@pytest.fixture(autouse=True)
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
def admin(db):
    """A superuser with no team role."""
    # Account right only.
    return client_for(User.objects.create_superuser("test-admin"))


@pytest.fixture
def treasury(make_user):
    """A client that may see funding codes and costs."""
    # Treasury user.
    return client_for(make_user(Role.TREASURY))


def plan(**filters) -> dict:
    """A daily schedule that is due now."""
    # Body.
    return {"schedule": {"every": "day", "at": "00:00", "filters": filters}}


def cells_of(content: bytes) -> str:
    """Every cell of an Excel file as one text."""
    # Sheet.
    sheet = load_workbook(io.BytesIO(content)).active
    # Joined.
    return " | ".join(str(cell.value) for row in sheet.iter_rows() for cell in row)


def test_administrator_without_a_role_lists_and_schedules_but_reads_nothing(admin, banks):
    """Every report is listed with canRun false and no files; saving works, building a file does not."""
    # Saved.
    assert admin.put("/api/reports/R7/schedule", plan(), format="json").status_code == 200
    # One file made.
    assert run_due_reports() == 1
    # The list.
    reports = admin.get("/api/reports").json()
    # All of them, none to run except the audit trail, which an administrator may read.
    assert {r["id"]: r["canRun"] for r in reports} == {key: key == "R9" for key in catalog.REPORTS}
    # R7 is the seventh: its schedule shows.
    assert reports[6]["schedule"]["every"] == "day"
    # Its file does not.
    assert reports[6]["runs"] == []
    # Still no right to build it.
    assert admin.post("/api/reports/R7/excel", {}, format="json").status_code == 403


def test_only_an_administrator_schedules(api, treasury, make_user, db):
    """Trade, Treasury and Audit may not save or switch off a schedule; a user with no role sees no list."""
    # Users who may read the report.
    for client in (api[0], treasury, client_for(make_user(Role.AUDIT))):
        # Save and switch off.
        for body in (plan(), {"schedule": None}):
            # Refused.
            assert client.put("/api/reports/R6/schedule", body, format="json").status_code == 403
    # Nothing saved.
    assert not ScheduledReport.objects.exists()
    # No role, no list.
    assert client_for(make_user()).get("/api/reports").status_code == 403


def test_schedule_trade_filter_is_stored_as_the_number(admin):
    """T-12 and 12 are stored as 12; any other text is refused with a plain message."""
    # Both forms.
    for text in ("T-12", "12", "t-12"):
        # Saved.
        answer = admin.put("/api/reports/R5/schedule", plan(trade=text), format="json")
        # As the number.
        assert answer.json()["schedule"]["filters"] == {"trade": "12"}
    # Other text.
    for text in ("TC-12", "T-", "1 or 1", "T-0"):
        # Refused.
        answer = admin.put("/api/reports/R5/schedule", plan(trade=text), format="json")
        # Plain message.
        assert answer.status_code == 422 and "for example T-12" in str(answer.json())


def test_one_failing_report_does_not_stop_the_later_ones(admin, monkeypatch, caplog):
    """The failure is logged and shown on its schedule; the next report is made; a good run clears it."""
    # Two due schedules; R1 runs first.
    for report in ("R1", "R5"):
        # Saved.
        admin.put(f"/api/reports/{report}/schedule", plan(), format="json")

    def broken(_filters, _user):
        """A builder that fails."""
        # Any fault.
        raise RuntimeError("made-up fault")

    # R1 fails.
    with monkeypatch.context() as patch, caplog.at_level(logging.ERROR):
        # Broken builder.
        patch.setitem(schedules.REPORTS, "R1", catalog.Entry("Broken", "", broken, catalog.mis_viewer))
        # Only R5 is made.
        assert run_due_reports() == 1
    # Logged with its id.
    assert "R1 failed" in caplog.text and GeneratedReport.objects.get().source == "R5"
    # On the schedule, in plain words.
    found = {r["id"]: r["failure"] for r in admin.get("/api/reports").json()}
    # Only R1.
    assert found["R1"]["message"] == schedules.FAILED and found["R5"] is None
    # Still due, and good again.
    assert run_due_reports() == 1
    # Cleared.
    assert admin.get("/api/reports").json()[0]["failure"] is None


def test_new_reports_can_be_scheduled(admin, banks):
    """The consolidated view and the comparison of suppliers and banks are in the list and run."""
    # A trade.
    line_for(trade_with(), banks[0])
    # Both reports.
    for report in ("R11", "R12"):
        # Saved.
        assert admin.put(f"/api/reports/{report}/schedule", plan(), format="json").status_code == 200
    # Both made.
    assert run_due_reports() == 2 and not ScheduledReport.objects.exclude(failed_at=None).exists()
    # Files with costs are restricted.
    assert all(GeneratedReport.objects.values_list("restricted", flat=True))


def test_comparison_report_holds_suppliers_and_banks(treasury, banks):
    """R12 lists every supplier side by side and, under them, every bank."""
    # One trade.
    lc_for(trade_with(), banks[0])
    # File.
    header, rows = table_of(treasury, "/api/reports/R12/excel", {})
    # Supplier columns.
    assert header[:2] == ("Measure, by supplier", "Test Seller SA")
    # Bank columns.
    assert ("Measure, by bank", "Test Bank P", "Test Bank Q") in [row[:3] for row in rows]


def test_supplier_comparison_reads_names_with_commas(treasury, banks):
    """Names, master ids, a list or the older comma text: each gives the picked suppliers, one column each."""
    # Linked seller.
    master = Supplier.objects.create(name="Alpha Test Oils")
    # Three trades.
    for name, supplier in (("Alpha Test Oils", master), ("Beta Oils, Inc", None), ("Inc", None)):
        # One each.
        lc_for(trade_with(seller_name=name, supplier=supplier), banks[0], confirmation_pct=COST)
    # What the screens can send.
    picks = (
        [str(master.pk), "Beta Oils, Inc"],
        ["Alpha Test Oils", "Beta Oils, Inc"],
        "Alpha Test Oils,Beta Oils, Inc",
        f"{master.pk},Beta Oils, Inc",
    )
    # Each of them.
    for pick in picks:
        # File.
        header, rows = table_of(treasury, "/api/exports/mis-compare", {"kind": "suppliers", "pick": pick})
        # Only the picked ones.
        assert header == ("Measure", "Alpha Test Oils", "Beta Oils, Inc")
        # The flag first, the exact label of the average.
        assert rows[0] == ("In supplier master", "Yes", "No")
        # Simple average.
        assert ("Average confirmation cost (simple average)", COST, COST) in rows


def test_bank_comparison_reads_a_repeated_parameter(api, banks):
    """A form that repeats pick works too, with a MIS filter; costs stay out for a Trade user."""
    # One LC.
    lc_for(trade_with(), banks[0], confirmation_pct=COST)
    # Repeated parameter.
    body = {"kind": "banks", "pick": [str(bank.pk) for bank in banks], "stage": "Trade confirmation"}
    # Form data.
    answer = api[0].post("/api/exports/mis-compare", body)
    # Made.
    assert answer.status_code == 201, answer.json()
    # Cells.
    text = cells_of(api[0].get(answer.json()["url"]).content)
    # Both banks, no cost line.
    assert "Test Bank P" in text and "Test Bank Q" in text and "confirmation cost" not in text


def test_comparison_refuses_bad_picks(api, db):
    """Nothing picked, a wrong kind or an unknown filter is refused with a plain message."""
    # Bad bodies.
    for body in (
        {"kind": "suppliers"},
        {"kind": "suppliers", "pick": []},
        {"kind": "suppliers", "pick": [{}]},
        {"kind": "ports", "pick": "1"},
        {"kind": "banks", "pick": "1", "colour": "red"},
    ):
        # Refused.
        assert api[0].post("/api/exports/mis-compare", {"filters": body}, format="json").status_code == 422


@pytest.fixture
def two_trades(banks):
    """The same records on a confirmed trade and on one nobody confirmed."""
    # Both trades.
    trades = [
        trade_with({"price": "USD 1"}, status, tc_reference=f"TST-TC-{status}")
        for status in ("confirmed", "pending")
    ]
    # Records of each.
    for trade in trades:
        # A contract with a difference, not confirmed.
        contract_for(trade, "pending").reconciliation.create(label="Price", outcome="variance")
        # Line, quote and LC.
        lc_for(trade, banks[0], line=line_for(trade, banks[0], funding_code="FC"))
        # An action.
        record_action(None, "TEST", trade, "Did a test")
    # Confirmed one first.
    return trades


@pytest.mark.parametrize("report", ["R1", "R2", "R3", "R4", "R5", "R8", "R9", "R11"])
def test_reports_hold_confirmed_trades_only(two_trades, make_user, report):
    """With no filter, and with the trade's own filter, a trade nobody confirmed is in no report."""
    # Audit user: reads every report.
    audit, url = client_for(make_user(Role.AUDIT)), f"/api/reports/{report}/excel"
    # No filter.
    found = column_of(table_of(audit, url, {}), "Trade ID")
    # The confirmed trade only; R9 also has rows on no trade.
    assert {str(cell) for cell in found if cell} == {str(two_trades[0].pk)}
    # Beside the broker's TC number (Q-S6-F01-1).
    assert set(filter(None, column_of(table_of(audit, url, {}), "TC number"))) == {"TST-TC-confirmed"}
    # The other trade's own filter.
    rows = table_of(audit, url, {"trade": f"T-{two_trades[1].pk}"})[1]
    # Nothing.
    assert not any(map(any, rows))


def test_edited_fields_report_holds_confirmed_trades_only(two_trades, treasury):
    """R10 is per supplier, so the fields of an unconfirmed trade must not be counted."""
    # One field on each trade; one counted.
    assert column_of(table_of(treasury, "/api/reports/R10/excel", {}), "Fields read") == [1]


def test_bank_and_status_filters_hold_for_the_row_itself(treasury, banks):
    """A trade with two banks gives only the LC, or quote, of the bank and status asked for."""
    # One trade, two lines.
    trade = trade_with()
    # An LC at the bank and a draft.
    for bank, status in zip(banks, ("given", "draft"), strict=True):
        # Line with a quote, and its LC.
        lc_for(trade, bank, status, line=line_for(trade, bank, funding_code=f"FC {bank.name}"))
    # A parked draft never shows.
    lc_for(trade, banks[1], "cancelled")
    # Filters and the bank they leave.
    cases = (({"bank": str(banks[1].pk)}, "Test Bank Q"), ({"status": "Given to bank"}, "Test Bank P"))
    # LC register, then quotes.
    for report in ("R5", "R4"):
        # Each filter.
        for filters, name in cases:
            # Banks in the file.
            found = column_of(table_of(treasury, f"/api/reports/{report}/excel", filters), "Bank")
            # Only that one.
            assert len(found) == 1 and found[0].startswith(name)


@pytest.fixture
def secret_terms(banks):
    """A trade whose quote, LC and audit trail hold a funding code and a cost."""
    # Trade with terms.
    trade = trade_with()
    # Line and quote.
    line = line_for(trade, banks[0], funding_code=SECRET, rate=f"{COST}%")
    # LC with the same terms.
    lc_for(trade, banks[0], line=line, funding_code=SECRET, confirmation_pct=COST)
    # Treasury changed the terms; the values are in the audit trail.
    change = Change("Set the funding code", "Quote: funding code", "OLD", SECRET)
    # Audit row.
    record_action(None, "CMD_editQuote", trade, change)
    # Ids for the filters; PostgreSQL does not count from 1 again in each test.
    return str(trade.pk), str(banks[0].pk)


def text_of(client, url: str, filters: dict) -> str:
    """The text of an export, or nothing when the user may not build it."""
    # Build.
    answer = client.post(url, {"filters": filters}, format="json")
    # Refused for rights.
    if answer.status_code == 403:
        # No file.
        return ""
    # Cells.
    return cells_of(client.get(answer.json()["url"]).content)


@pytest.mark.parametrize("key", [*catalog.REPORTS, *catalog.VIEWS])
def test_no_export_gives_costs_without_the_financing_right(secret_terms, api, admin, key):
    """No file a Trade user or an administrator without a role can build holds a code or a cost."""
    # Report or screen export.
    url = f"/api/reports/{key}/excel" if key in catalog.REPORTS else f"/api/exports/{key}"
    # The trade and the bank of the test.
    filters = NEEDED[key](*secret_terms) if key in NEEDED else {}
    # Both users together.
    text = text_of(api[0], url, filters) + text_of(admin, url, filters)
    # No leak.
    assert SECRET not in text and str(COST) not in text


def test_audit_list_hides_quote_values_without_the_financing_right(secret_terms, admin, make_user):
    """An administrator without a role reads "Hidden"; an Audit user reads the values."""
    # No right.
    hidden = str(admin.get("/api/audit").json())
    # The change shows, its values do not.
    assert SECRET not in hidden and "Hidden" in hidden
    # With the right.
    assert SECRET in str(client_for(make_user(Role.AUDIT)).get("/api/audit").json())


def test_average_cost_has_the_agreed_label(treasury, banks):
    """The supplier and bank tables name the average as a simple average, and flag unknown sellers."""
    # One LC.
    lc_for(trade_with(), banks[0], confirmation_pct=COST)
    # Four files.
    for url in (
        "/api/reports/R6/excel",
        "/api/reports/R7/excel",
        "/api/exports/mis-suppliers",
        "/api/exports/mis-banks",
    ):
        # Value under the label.
        found = column_of(table_of(treasury, url, {}), "Average confirmation cost (simple average)")
        # The one counted LC.
        assert COST in found
    # Flag.
    assert column_of(table_of(treasury, "/api/reports/R6/excel", {}), "In supplier master") == ["No"]


def test_edited_fields_report_covers_every_document(treasury, banks):
    """R10 counts vessel and quote readings as well."""
    # Trade with a TC.
    trade = trade_with({"price": "USD 1"})
    # Quote reading.
    line_for(trade, banks[0], extraction=reading("bank_quote", {"funding_code": "FC"}), edits={"conf": "old"})
    # Vessel reading.
    trade.nominations.update(extraction=reading("vessel_nomination", {"eta": "x"}))
    # File.
    table = table_of(treasury, "/api/reports/R10/excel", {})
    # Documents and edits.
    assert dict(zip(column_of(table, "Document"), column_of(table, "Fields edited"), strict=True)) == {
        "Funding quote": 1,
        "Trade confirmation": 0,
        "Vessel nomination": 0,
    }
