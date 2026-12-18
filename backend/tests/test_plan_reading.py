"""Module: tests / reading real-looking LC plan files.
Group names above repeated titles, merged cells, hidden and extra sheets, notes below the table, amounts in
millions and unclear values. Every name and value is made up.
Scope: decisions D31, D43; DEV_CHANGES section 0
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook

from apps.masters.models import AppSetting, Commodity
from apps.plan.cells import day_cell, number_cell, payment_cell
from apps.plan.columns import SETTING, save_columns
from apps.plan.models import LCLine, PlanChange, PlanVersion
from tests.plan_helpers import (  # noqa: F401 - the fixture is used by name
    TITLES,
    do,
    only_line,
    plan,
    plan_file,
    read,
    row,
    upload,
)

# A wide layout: group names above, titles below, with "Rate" and "Qty" twice.
GROUPS = ["", "", "", "", "", "Letter of Credit", None, None, "Interim", None]
# Titles below them.
WIDE = [
    "LC Date",
    "LC issuing Bank",
    "Supplier",
    "Vessel",
    "Product",
    "Qty",
    "Rate",
    "Amount",
    "Rate",
    "Qty",
]


def edited(content: bytes, change) -> bytes:
    """A plan file after a change of its workbook."""
    # Opened.
    book = load_workbook(BytesIO(content))
    # Changed.
    change(book)
    # Into memory.
    out = BytesIO()
    # Saved.
    book.save(out)
    # Bytes.
    return out.getvalue()


def wide_file() -> bytes:
    """The wide layout with one line, and loose notes below the table."""

    def fill(book) -> None:
        """Replace the simple table."""
        # A fresh sheet.
        sheet = book.active
        # Nothing of the old one.
        sheet.delete_rows(1, 20)
        # Groups, titles, one line and the notes.
        for cells in (
            GROUPS,
            [*WIDE, "Tenor of LC"],
            [date(2026, 12, 20), "Alpha Bank", "Test Seller SA", "MT TEST", "Test oil", 1000, 1174, 1174000]
            + [0.5, 900, 180],
            [],
            ["Please check the bank charges with the desk"],
            [None, "Beta Bank", None, None, None, None, None, None, None, None, None],
        ):
            # Each row.
            sheet.append(cells)

    # In the same kind of file.
    return edited(plan_file(row()), fill)


def test_wide_layout_is_suggested_and_read(plan):
    """Repeated titles get the group name in front, the first choice is filled in (D43)."""
    # A commodity of the master.
    Commodity.objects.create(hs_code="15121110", description="Test oil")
    # Nobody chose the columns yet.
    AppSetting.objects.filter(key=SETTING).delete()
    # First file.
    upload(plan["finance"], wide_file())
    # What the screen offers.
    offer = plan["finance"].get("/api/plan").json()["columns"]
    # Rate and quantity of the LC, not of the interim part.
    assert [offer["suggested"]["columns"][key] for key in ("qty", "rate", "tenor")] == [
        "Letter of Credit / Qty",
        "Letter of Credit / Rate",
        "Tenor of LC",
    ]
    # Accepted as it is.
    answer = do(plan["finance"], type="mapColumns", version=offer["version"], **offer["suggested"])
    # Read.
    assert answer.status_code == 200, answer.json()
    # One line; the note and the lone bank are none.
    line = only_line()
    # Its values.
    assert (line.quantity_mt, line.rate, line.payment_days) == (1000, 1174, 180)


def test_merged_bank_cell_counts_for_every_row(plan):
    """A bank written once for three rows belongs to all three (D31)."""
    # Three vessels.
    content = plan_file(row(), row(qty=2000, vessel="MT B"), row(qty=3000, vessel="MT C"))
    # One cell for the bank.
    upload(plan["finance"], edited(content, lambda book: book.active.merge_cells("B4:B6")))
    # The same bank three times.
    assert list(LCLine.objects.values_list("bank__name", flat=True)) == ["Alpha Bank"] * 3


def test_total_in_the_bank_column_is_no_line(plan):
    """A total row is left out wherever its word stands."""

    def move_total(book) -> None:
        """The word in the bank column."""
        # Out of the first column, into the second.
        book.active["A5"], book.active["B5"] = None, "Total"

    # One line and the total.
    upload(plan["finance"], edited(plan_file(row()), move_total))
    # One line.
    assert LCLine.objects.count() == 1


def test_hidden_sheet_is_not_read(plan):
    """An old hidden copy in front of the plan does not count."""

    def hide_old(book) -> None:
        """A hidden copy with another quantity, first in the file."""
        # The copy.
        old = book.copy_worksheet(book.active)
        # Another quantity.
        old.title, old["E4"], old.sheet_state = "Old", 9999, "hidden"
        # In front.
        book.move_sheet(old, -1)

    # Uploaded.
    upload(plan["finance"], edited(plan_file(row()), hide_old))
    # The visible one.
    assert only_line().quantity_mt == 1000


def test_second_sheet_with_the_same_columns_is_asked_for(plan):
    """With two visible plans in one file a person chooses the sheet; nothing is dropped silently."""

    def add_month(book) -> None:
        """A second month."""
        # The copy.
        book.copy_worksheet(book.active).title = "January"
        # Another name for the first one too.
        book.worksheets[0].title = "December"

    # Uploaded.
    upload(plan["finance"], edited(plan_file(row()), add_month))
    # The newest version.
    version = PlanVersion.objects.first()
    # Waits, with both names.
    assert version.status == "needsColumns" and "December, January" in version.reason


@pytest.mark.parametrize(
    ("title", "value", "rate"),
    [
        ("Value USD", 1174000, 1174),
        ("Value USD", 1174333, "1174.333"),
    ],
)
def test_rate_is_worked_out_from_the_value(plan, title, value, rate):
    """The rate comes from the LC value and the quantity (D31)."""
    # A value in place of the rate.
    titles = {key: name for key, name in TITLES.items() if key != "rate"} | {"value": title}
    # Chosen before.
    save_columns("Sheet", 3, titles)
    # One line.
    upload(plan["finance"], plan_file(row(value=value), titles=titles))
    # Per MT.
    assert only_line().rate == Decimal(rate)


@pytest.mark.parametrize(
    ("title", "value"),
    [("Value (USD mn)", 1.174), ("Value", "USD 1.174 million"), ("Value (USD mn)", "1.174")],
)
def test_value_in_millions_is_proposed_not_taken(plan, title, value):
    """A value in millions gives the right rate, and a person confirms it first (D31)."""
    # A value in place of the rate.
    titles = {key: name for key, name in TITLES.items() if key != "rate"} | {"value": title}
    # Chosen before.
    save_columns("Sheet", 3, titles)
    # One line.
    upload(plan["finance"], plan_file(row(value=value), titles=titles))
    # The question about the rate.
    change = PlanChange.objects.exclude(question="").get(key="rate")
    # The right rate, not in use yet.
    assert (Decimal(change.after), only_line().rate) == (1174, None)


@pytest.mark.parametrize("text", ["10 to 20 Dec 2026", "Dec 2026", "20-Dec", "05/01/2027", "W/C 21 Dec 2026"])
def test_unclear_dates_are_not_sure(text):
    """A range, a month, a date without a year or with two readings goes to a person (S4-D01)."""
    # Never above the limit for "sure".
    assert day_cell(text).confidence < 90


@pytest.mark.parametrize(
    ("kind", "days", "expected"),
    [
        ("180 days from BL", None, "180"),
        ("Usance", 180, "180"),
        ("Sight", None, "sight"),
        ("CAD", None, "cad"),
    ],
)
def test_payment_from_one_or_two_columns(kind, days, expected):
    """Type and days can be in one cell or in two (D43)."""
    # Read.
    cell = payment_cell(kind, days)
    # The value says it.
    assert expected in str(cell.value)


def test_crore_and_lakh():
    """Indian number words are understood but shown to a person."""
    # Both factors.
    crore, lakh = number_cell("1.5 crore", Decimal("0.01")), number_cell("2 lakh", Decimal("0.01"))
    # Their numbers.
    assert (Decimal(crore.value), Decimal(lakh.value)) == (15_000_000, 200_000)
    # Not sure enough to pass without a look.
    assert max(crore.confidence, lakh.confidence) < 100


def test_wrong_columns_can_be_chosen_again(plan):
    """Finance can correct the columns of the version in use; its lines are read again (S4-D01)."""
    # Quantity and rate exchanged.
    AppSetting.objects.filter(key=SETTING).delete()
    # The file.
    upload(plan["finance"], plan_file(row()))
    # Its version.
    body = {"type": "mapColumns", "version": str(PlanVersion.objects.get().pk), "sheet": "Sheet"}
    # Wrong.
    wrong = TITLES | {"qty": TITLES["rate"], "rate": TITLES["qty"]}
    # Read with them.
    do(plan["finance"], **body, headerRow=3, columns=wrong)
    # Wrong quantity.
    assert only_line().quantity_mt == 1174
    # Corrected.
    answer = do(plan["finance"], **body, headerRow=3, columns=TITLES)
    # Accepted, and one line with the right quantity.
    assert answer.status_code == 200 and only_line().quantity_mt == 1000


def test_title_that_is_not_in_the_file_is_refused(plan):
    """A typing mistake in a title is named and nothing is stored (S4-D01)."""
    # Nobody chose the columns yet.
    AppSetting.objects.filter(key=SETTING).delete()
    # The file.
    upload(plan["finance"], plan_file(row()))
    # A title nobody wrote.
    body = {"version": str(PlanVersion.objects.get().pk), "sheet": "Sheet", "headerRow": 3}
    # Chosen.
    answer = do(plan["finance"], type="mapColumns", **body, columns=TITLES | {"bank": "Nope"})
    # Named.
    assert answer.status_code == 422 and "Nope" in answer.json()["detail"]


def test_new_serial_numbers_do_not_exchange_lines(plan):
    """A line number that only counts rows does not move one LC onto another (D32)."""
    # A column with running numbers.
    titles = {"ref": "S.No"} | TITLES
    # Chosen before.
    save_columns("Sheet", 3, titles)
    # Two lines.
    second = row(ref=2, bank="Beta Bank", vessel="MT B", qty=2000)
    # First version.
    upload(plan["finance"], plan_file(row(ref=1), second, titles=titles))
    # The line at the second bank.
    beta = LCLine.objects.get(bank__name="Beta Bank")
    # Without the first row, so the second one is number 1 now.
    upload(plan["finance"], plan_file(second | {"ref": 1}, titles=titles))
    # The same line is still at its bank with its quantity.
    beta.refresh_from_db()
    # Unchanged.
    assert (beta.bank.name, beta.quantity_mt, beta.removed) == ("Beta Bank", 2000, False)


def test_stale_version_stays_readable(plan):
    """Reading a second version keeps the lines of the first one that did not change."""
    # Two versions.
    read(plan, row())
    # The second one with a new line.
    shown = read(plan, row(), row(qty=500, vessel="MT B"))
    # Two lines.
    assert len(shown["lines"]) == 2
