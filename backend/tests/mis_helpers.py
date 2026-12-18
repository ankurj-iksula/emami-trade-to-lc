"""Module: tests / made-up trades for the MIS, report and export tests.
Builds confirmed trades with readings, vessels, LC lines, quotes and LCs in a line or two. Every
name, number and bank is made up.
Scope: tooling
"""

import io

from django.utils import timezone
from openpyxl import load_workbook

from apps.extraction.models import ExtractedField, Extraction
from apps.lc.models import LCApplication
from apps.plan.models import LCLine
from apps.trades.models import ReviewStatus, SalesContract, Trade, TradeConfirmation
from apps.vessels.models import VesselNomination
from tests.line_helpers import add_line, add_quote


def reading(kind: str, values: dict[str, str], edited: tuple = ()) -> Extraction:
    """Purpose:  A reading with one field per value.
    Inputs:   kind - document kind; values - key to text; edited - keys that carry a user's change.
    Output:   the Extraction.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The document.
    made = Extraction.objects.create(kind=kind, status="confirmed")
    # Its fields.
    for key, value in values.items():
        # The same value as an edit when asked.
        change = value if key in edited else ""
        # Read value, and the edit.
        ExtractedField.objects.create(
            extraction=made, key=key, label=key, extracted_value=value, edited_value=change
        )
    # Reading.
    return made


def trade_with(tc: dict | None = None, status: str = ReviewStatus.CONFIRMED, **columns) -> Trade:
    """Purpose:  A trade with a TC of the given status.
    Inputs:   tc - fields of its reading, or None; status - TC status; columns - trade columns.
    Output:   the trade.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Made-up defaults, the caller's values on top.
    values = {"tc_reference": "TST-TC-9", "seller_name": "Test Seller SA", "commodity": "Test oil"} | columns
    # The trade.
    trade = Trade.objects.create(**values)
    # Its TC.
    TradeConfirmation.objects.create(
        trade=trade, status=status, extraction=reading("trade_confirmation", tc) if tc else None
    )
    # Trade.
    return trade


def contract_for(trade: Trade, status: str = ReviewStatus.CONFIRMED, **values) -> SalesContract:
    """Purpose:  A sales contract of the trade.
    Inputs:   trade; status - its status; values - other columns.
    Output:   the contract.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One row.
    return SalesContract.objects.create(trade=trade, status=status, **values)


def line_for(trade: Trade, bank, quantity=1000, **quote) -> LCLine:
    """Purpose:  An LC line that finance released, with an approved vessel.
    Inputs:   trade; bank; quantity - MT; quote - quote columns and "rate", the confirmation rate.
    Output:   the line.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Approved vessel, made once.
    nomination, _ = VesselNomination.objects.get_or_create(
        trade=trade, defaults={"vessel_name": "MT TEST STAR", "status": "approved"}
    )
    # The line at the bank.
    line = add_line(trade, bank, quantity, nomination=nomination)
    # Its quote with the go-ahead.
    add_quote(line, **{"funding_code": "", "go_ahead_at": timezone.now()} | quote)
    # Read again, so that the quote is known.
    return LCLine.objects.get(pk=line.pk)


def lc_for(trade: Trade, bank, status: str = "approved", **values):
    """Purpose:  An LC of the trade at one bank.
    Inputs:   trade; bank; status - stored status; values - other columns, and
              line, which is made when left out.
    Output:   the LC.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Its line, if the caller has one.
    line = values.pop("line", None)
    # Made-up defaults, the caller's values on top.
    columns = {"quantity_mt": 1000, "amount": 500000} | values
    # Every LC that counts has a line, with the same cost.
    if line is None and status != "cancelled":
        # Released line.
        line = line_for(trade, bank, rate=f"{values.get('confirmation_pct', 1)}%")
    # With the bank.
    if status in ("given", "issued"):
        # Today.
        LCLine.objects.filter(pk=line.pk).update(given_on=timezone.localdate())
    # The LC.
    return LCApplication.objects.create(trade=trade, bank=bank, status=status, line=line, **columns)


def table_of(client, url: str, filters: dict) -> tuple[tuple, list[tuple]]:
    """Purpose:  Export to Excel and read the file back.
    Inputs:   client; url - export or report address; filters - the filters.
    Output:   the header row and the rows under it.
    Errors:   AssertionError when the file is not made.
    Security: test data only.
    Scope:    tooling
    """
    # Build the file.
    answer = client.post(url, {"filters": filters}, format="json")
    # Made, or show why not.
    assert answer.status_code == 201, answer.json()
    # Download it.
    content = client.get(answer.json()["url"]).content
    # Cells.
    rows = list(load_workbook(io.BytesIO(content)).active.iter_rows(values_only=True))
    # Header and data.
    return rows[0], rows[1:]


def column_of(table: tuple, title: str) -> list:
    """Purpose:  The cells under one column title.
    Inputs:   table - from table_of; title - column title.
    Output:   the cells.
    Errors:   ValueError when there is no such column.
    Security: test data only.
    Scope:    tooling
    """
    # Header and rows.
    header, rows = table
    # Place of the column.
    at = header.index(title)
    # Its cells.
    return [row[at] for row in rows]
