"""Module: tests / made-up LC plan files and the world they are read in.
Every bank, supplier, vessel and value is made up.
Scope: tooling; decisions D31 to D34
"""

from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from apps.core.roles import Role
from apps.masters.models import Bank, Supplier
from apps.plan.columns import save_columns
from apps.plan.models import LCLine, PlanChange
from apps.trades.models import Stage, Trade
from apps.vessels.models import VesselNomination
from tests.helpers import client_for

# Column titles of the made-up plan, by key.
TITLES = {
    "date": "LC Date",
    "bank": "LC Bank",
    "supplier": "Supplier",
    "vessel": "Vessel",
    "qty": "Qty (MT)",
    "payment": "Payment",
    "rate": "Rate USD",
}
# One good row.
ROW = {
    "date": date(2026, 12, 20),
    "bank": "Alpha Bank",
    "supplier": "Test Seller SA",
    "vessel": "MT TEST",
    "qty": 1000,
    "payment": "180 days from BL",
    "rate": 1174,
}


def row(**changes) -> dict:
    """Purpose:  A row of the plan with some values changed.
    Inputs:   changes - values by key.
    Output:   the row.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Changed copy.
    return ROW | changes


def plan_file(*rows: dict, titles: dict = TITLES) -> bytes:
    """Purpose:  An Excel file with a heading, the titles in row 3, the rows and a total.
    Inputs:   rows - the rows; titles - column titles by key.
    Output:   the file content.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # New book.
    book = Workbook()
    # Heading and an empty row.
    book.active.append(["LC plan of the test company"])
    # Empty.
    book.active.append([])
    # Titles.
    book.active.append(list(titles.values()))
    # Rows.
    for item in rows:
        # In the order of the titles.
        book.active.append([item[key] for key in titles])
    # A total, which is no LC line.
    book.active.append(["Total", None, None, None, sum(item["qty"] for item in rows)])
    # Into memory.
    out = BytesIO()
    # Saved.
    book.save(out)
    # Bytes.
    return out.getvalue()


def upload(client, content: bytes, name: str = "LC plan.xlsx"):
    """Purpose:  Upload one plan file as a user does on the plan screen.
    Inputs:   client - of a user; content - the file; name - its name.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # An Excel file.
    file = SimpleUploadedFile(name, content, content_type="application/octet-stream")
    # The answer.
    return client.post("/api/uploads", {"file": file, "kind": "lc_plan"}, format="multipart")


def read(world, *rows: dict) -> dict:
    """Purpose:  Upload a version and give the plan screen after it.
    Inputs:   world - the plan fixture; rows - the rows.
    Output:   the body of GET /api/plan.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Uploaded by finance.
    answer = upload(world["finance"], plan_file(*rows))
    # Stored.
    assert answer.status_code == 201, answer.json()
    # The screen.
    return world["finance"].get("/api/plan").json()


def do(client, **body):
    """Purpose:  One action on the plan.
    Inputs:   client - of a user; body - type and keys.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The answer.
    return client.post("/api/plan/actions", body, format="json")


def command(client, trade, **body):
    """Purpose:  One command on a trade.
    Inputs:   client - of a user; trade; body - type and keys.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The answer.
    return client.post(f"/api/trades/{trade.pk}/actions", body, format="json")


def only_line() -> LCLine:
    """Purpose:  The one line of the plan, read again.
    Inputs:   none.
    Output:   the line.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One line.
    return LCLine.objects.get(removed=False)


def questions() -> list[tuple[str, str]]:
    """Purpose:  Key and kind of every question that waits for an answer.
    Inputs:   none.
    Output:   (key, kind) of each.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Open ones.
    return list(PlanChange.objects.filter(result="").exclude(question="").values_list("key", "question"))


def make_trade(supplier, reference: str, **columns) -> Trade:
    """Purpose:  A trade for 2,000 MT with one vessel in play.
    Inputs:   supplier; reference - contract number; columns - other columns.
    Output:   the trade.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Made-up defaults, the caller's values on top.
    values = {"stage": Stage.FINANCING, "quantity_mt": Decimal(2000), "price_per_mt": Decimal(1174)} | columns
    # The trade.
    trade = Trade.objects.create(
        supplier=supplier, seller_name=supplier.name, contract_reference=reference, tolerance="2%", **values
    )
    # Its vessel.
    VesselNomination.objects.create(trade=trade, vessel_name="MT TEST", status="approved")
    # The trade.
    return trade


@pytest.fixture
def plan(make_user, settings, tmp_path) -> dict:
    """Purpose:  Two banks, a supplier, a trade, the known columns and signed-in clients of each role.
    Inputs:   make_user, settings, tmp_path - fixtures.
    Output:   records and clients by name.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path
    # Banks.
    banks = [
        Bank.objects.create(
            name=f"{name} Bank", swift_code=f"{name.upper():X<8}", rfq_email=f"lc@{name}.example"
        )
        for name in ("Alpha", "Beta")
    ]
    # Supplier.
    supplier = Supplier.objects.create(name="Test Seller SA", documents_46a="Invoice")
    # Columns chosen before.
    save_columns("Sheet", 3, TITLES)
    # The person who releases lines.
    boss = make_user(Role.FINANCE)
    # With an address in the company, so that an email of this person counts.
    boss.email = f"boss@{settings.COMPANY_MAIL_DOMAIN}"
    # Saved.
    boss.save()
    # Everything the tests need.
    return {
        "banks": banks,
        "supplier": supplier,
        "trade": make_trade(supplier, "SC-T-1"),
        "trade_team": client_for(make_user(Role.TRADE)),
        "boss": boss,
        "finance": client_for(boss),
        "audit": client_for(make_user(Role.AUDIT)),
        "desk": client_for(make_user(Role.IMPORT_EXPORT)),
    }
