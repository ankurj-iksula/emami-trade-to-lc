"""Module: tests / MIS, reports, schedules and Excel exports.
The consolidated MIS view (one row per bank tranche, costs only for financing viewers), the report
list, Excel files with formula-safe cells, schedules saved for download, and the rights on each.
Every value is made up.
Scope: BRD S6-A01 to S6-A07; defaults Q-S6-A02-1, Q-S6-A03-1, Q-S6-A06-1, Q-S6-A07-1
"""

import io

import pytest
from django.utils import timezone
from openpyxl import load_workbook

from apps.core.roles import Role
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.lc.models import LCApplication
from apps.masters.models import Bank
from apps.reports.models import GeneratedReport
from apps.reports.schedules import run_due_reports
from apps.trades.models import ReviewStatus, TradeConfirmation
from apps.vessels.models import VesselNomination
from tests.helpers import client_for

# Made-up funding code.
FUNDING = "TEST-FC-1"


@pytest.fixture
def media(settings, tmp_path):
    """Purpose:  Keep generated files under the test's temp folder.
    Inputs:   settings - Django settings fixture; tmp_path - pytest temp folder.
    Output:   the folder.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Folder.
    return tmp_path


@pytest.fixture
def world(new_trade):
    """Purpose:  A confirmed trade with an approved vessel, an approved allocation and an approved LC.
    Inputs:   new_trade - fixture.
    Output:   the trade.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # TC confirmed by a user.
    TradeConfirmation.objects.filter(trade=new_trade).update(status=ReviewStatus.CONFIRMED)
    # Approved vessel.
    nomination = VesselNomination.objects.create(trade=new_trade, vessel_name="MV Test", status="approved")
    # Approved allocation.
    request = FinancingRequest.objects.create(
        trade=new_trade, nomination=nomination, status="approved", approved_at=timezone.now()
    )
    # Two banks; only one is used.
    bank, _other = (
        Bank.objects.create(name="Test Bank A", swift_code="TESTAAAA"),
        Bank.objects.create(name="Test Bank B", swift_code="TESTBBBB"),
    )
    # Bank line with its quote.
    line = BankAllocation.objects.create(request=request, bank=bank, allocated_mt=1000)
    # Quote.
    BankQuote.objects.create(allocation=line, funding_code=FUNDING, confirmation_cost_pct=0.5, tenor_days=180)
    # Approved LC.
    LCApplication.objects.create(
        trade=new_trade, allocation=line, bank=bank, quantity_mt=1000, amount=500000, status="approved",
        funding_code=FUNDING, confirmation_pct=0.5, decided_at=timezone.now(),
    )  # fmt: skip
    # Trade.
    return new_trade


def test_mis_rows_stats_and_hidden_costs(world, api):
    """One row per tranche; LC counted; costs hidden from a user without the financing view right."""
    # Trade user.
    body = api[0].get("/api/mis").json()
    # One tranche row.
    row = body["rows"][0]
    # Values and hidden costs.
    assert len(body["rows"]) == 1 and row["lcStatus"] == "Approved" and row["fundingCode"] is None
    # Every bank listed, the used one counted.
    assert [b["lcCount"] for b in body["banks"]] == [1, 0] and body["banks"][0]["avgConfPct"] is None
    # Measures shape.
    assert set(body["measures"]) == {
        "tcToConfirmedHours",
        "vesselToLcApprovedDays",
        "editedSharePct",
        "variancesPerTrade",
        "unlinkedEmails",
        "unlinkedEmailsScope",
    }


def test_mis_costs_for_financing_viewers(world, make_user):
    """Treasury sees the funding code and the average confirmation cost."""
    # Treasury user.
    body = client_for(make_user(Role.TREASURY)).get("/api/mis").json()
    # Costs shown.
    assert body["rows"][0]["fundingCode"] == FUNDING and body["suppliers"][0]["avgConfPct"] == 0.5


def test_mis_filters_and_refusals(world, api, make_user):
    """Filters narrow the rows; bad filters are 422; no MIS right is 403; anonymous is 401."""
    # Stage filter that matches nothing.
    assert api[0].get("/api/mis", {"stage": "Vessel"}).json()["rows"] == []
    # Unknown key.
    assert api[0].get("/api/mis", {"colour": "red"}).status_code == 422
    # Bad date.
    assert api[0].get("/api/mis", {"from": "2026-13-40"}).status_code == 422
    # No MIS right.
    assert client_for(make_user(Role.IMPORT_EXPORT)).get("/api/mis").status_code == 403
    # Anonymous.
    assert client_for(None).get("/api/mis").status_code == 401


def test_report_list_by_right(api, make_user, db):
    """Trade sees the reports without costs-only and audit-only ones; Audit sees R9."""
    # Trade user.
    ids = [report["id"] for report in api[0].get("/api/reports").json()]
    # R4 and R9 hidden.
    assert "R4" not in ids and "R9" not in ids and "R6" in ids
    # Audit user.
    assert "R9" in [r["id"] for r in client_for(make_user(Role.AUDIT)).get("/api/reports").json()]


def test_report_excel_and_download(world, make_user, api, media):
    """Treasury builds R7; only that user downloads it; unknown reports are 404."""
    # Treasury.
    treasury = client_for(make_user(Role.TREASURY))
    # Build.
    answer = treasury.post("/api/reports/R7/excel", {}, format="json")
    # Link.
    url = answer.json()["url"]
    # Shape.
    assert (
        answer.status_code == 201
        and url.startswith("/api/files/rep-")
        and answer.json()["fileName"].endswith(".xlsx")
    )
    # Downloaded by its maker.
    assert treasury.get(url).status_code == 200
    # Not by another user.
    assert api[0].get(url).status_code == 404
    # Unknown report.
    assert treasury.post("/api/reports/R99/excel", {}, format="json").status_code == 404


def test_excel_cells_never_run_as_formulas(world, api, media):
    """Text that starts like a formula is stored with a leading quote."""
    # Formula-like text from a document.
    world.commodity = "=1+2"
    # Save.
    world.save(update_fields=["commodity"])
    # Export the trade list.
    url = api[0].post("/api/exports/trades", {"filters": {}}, format="json").json()["url"]
    # Workbook.
    sheet = load_workbook(io.BytesIO(api[0].get(url).content)).active
    # Neutralised.
    assert "'=1+2" in [cell.value for row in sheet.iter_rows() for cell in row]


def test_export_rights(world, api, make_user, media):
    """Allocation export needs the financing view right; unknown views are 404."""
    # Trade user has no financing view.
    assert (
        api[0]
        .post("/api/exports/allocation", {"filters": {"trade": str(world.pk)}}, format="json")
        .status_code
        == 403
    )
    # Treasury.
    treasury = client_for(make_user(Role.TREASURY))
    # Allowed.
    assert (
        treasury.post(
            "/api/exports/allocation", {"filters": {"trade": str(world.pk)}}, format="json"
        ).status_code
        == 201
    )
    # Unknown view.
    assert treasury.post("/api/exports/nothing", {"filters": {}}, format="json").status_code == 404


def test_schedule_saves_runs_and_switches_off(world, api, make_user, media):
    """An administrator saves a schedule, its run is saved for download, null switches it off."""
    # Finance may change the masters, which makes it the administrator.
    admin = client_for(make_user(Role.FINANCE))
    # Daily at midnight, so it is due now.
    body = {"schedule": {"every": "day", "at": "00:00", "filters": {}}}
    # A Trade user may not save it.
    assert api[0].put("/api/reports/R5/schedule", body, format="json").status_code == 403
    # Save.
    answer = admin.put("/api/reports/R5/schedule", body, format="json")
    # Shape.
    assert answer.status_code == 200 and answer.json()["schedule"]["every"] == "day"
    # Run due schedules.
    assert run_due_reports() == 1 and run_due_reports() == 0
    # Run listed for download (R5 is fourth for Trade, as R4 is hidden).
    runs = api[0].get("/api/reports").json()[3]["runs"]
    # Scheduled files are served to MIS viewers.
    assert len(runs) == 1
    # Download.
    assert api[0].get(runs[0]["url"]).status_code == 200
    # Bad frequency.
    assert (
        admin.put(
            "/api/reports/R5/schedule", {"schedule": {"every": "hour", "at": "00:00"}}, format="json"
        ).status_code
        == 422
    )
    # Switched off.
    assert admin.put("/api/reports/R5/schedule", {"schedule": None}, format="json").json()["schedule"] is None


def test_scheduled_file_with_costs_needs_financing_view(world, api, make_user, media):
    """A scheduled file holding costs is refused to a user without the financing view right."""
    # Schedule R7 (bank costs), as an administrator.
    client_for(make_user(Role.FINANCE)).put(
        "/api/reports/R7/schedule",
        {"schedule": {"every": "week", "at": "00:00", "filters": {}}},
        format="json",
    )
    # Run.
    run_due_reports()
    # The file.
    row = GeneratedReport.objects.get(source="R7")
    # Marked and refused.
    assert row.restricted and api[0].get(f"/api/files/rep-{row.pk}").status_code == 403
    # Not repeated within the same week.
    assert run_due_reports() == 0
