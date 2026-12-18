"""Module: tests / Excel exports of the trades list, the LC register and the audit log.
Each export takes exactly the filters its screen has and gives the rows the screen shows. Every value
is made up.
Scope: BRD S6-A06, S6-D04, S6-F17, P-M22
"""

import pytest

from apps.core.audit import Change, record_action
from apps.core.roles import Role
from apps.masters.models import Bank, Supplier
from apps.reports.screens import LC_KEYS, TRADE_KEYS
from tests.helpers import client_for
from tests.mis_helpers import column_of, lc_for, table_of, trade_with


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """Generated files go under the temp folder."""
    # Folder.
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def trades(db):
    """A linked trade at step 1 and one of an unknown seller at step 4."""
    # Master record.
    seller = Supplier.objects.create(name="Alpha Test Oils")
    # Step 1, waiting for the Trade team.
    first = trade_with(status="pending", supplier=seller, seller_name=seller.name, tc_reference="TST-TC-1")
    # Step 4, waiting for Treasury.
    second = trade_with(seller_name="Beta Oils, Inc", stage="financing", contract_reference="TST-SC-2")
    # Both.
    return first, second


def ids(client, view: str, filters: dict) -> list[str]:
    """The trade ids of an export."""
    # Column of the file.
    return [str(value) for value in column_of(table_of(client, f"/api/exports/{view}", filters), "Trade ID")]


def test_trades_export_gives_the_rows_of_the_screen(trades, make_user):
    """Step, supplier, view and search give the same trades as the list; no MIS right is needed."""
    # Import-Export sees trades and has no MIS right.
    client = client_for(make_user(Role.IMPORT_EXPORT))
    # Ids.
    first, second = (str(trade.pk) for trade in trades)
    # Filters of the screen and the trades they leave, newest first.
    cases = (
        ({}, [second, first]),
        ({"step": "1"}, [first]),
        ({"step": "4"}, [second]),
        ({"supplier": str(trades[0].supplier_id)}, [first]),
        ({"supplier": "Beta Oils, Inc"}, [second]),
        ({"q": "alpha test"}, [first]),
        ({"q": f"t-{second}"}, [second]),
        ({"q": "sc-2", "step": "1"}, []),
    )
    # Each of them.
    for filters, wanted in cases:
        # Same trades.
        assert ids(client, "trades", filters) == wanted, filters
    # The MIS export stays closed to this team.
    assert client.post("/api/exports/mis", {"filters": {}}, format="json").status_code == 403


def test_trades_export_follows_the_view_buttons(trades, api):
    """Needs me and Waiting on others give the trades the list marks that way."""
    # The list as the screen gets it.
    cards = api[0].get("/api/trades").json()
    # Each button and its rule on screen.
    rules = {"mine": lambda t: t["needsMe"], "waiting": lambda t: t["status"][str(t["current"])] == "waiting"}
    # Both.
    for view, rule in rules.items():
        # Same trades in the same order.
        assert ids(api[0], "trades", {"view": view}) == [t["id"] for t in cards if rule(t)]


def test_lc_register_export_takes_the_search(trades, make_user):
    """Bank, status, supplier and search give the LCs the register shows."""
    # Import-Export works on LCs.
    client = client_for(make_user(Role.IMPORT_EXPORT))
    # Banks.
    banks = [Bank.objects.create(name=f"Test Bank {x}", swift_code=f"TEST{x}XXX") for x in "PQ"]
    # A sent LC of the first trade and an issued one of the second.
    lc_for(trades[0], banks[0], "sent", vessel_name="MT TEST STAR")
    # Second.
    lc_for(trades[1], banks[1], "issued", lc_number="TEST-LC-7")
    # Ids.
    first, second = (str(trade.pk) for trade in trades)
    # Filters and the LCs they leave.
    cases = (
        ({}, [second, first]),
        ({"q": " test-lc-7 "}, [second]),
        ({"q": "TEST STAR"}, [first]),
        ({"q": "beta"}, [second]),
        ({"status": "Sent to bank"}, [first]),
        ({"bank": str(banks[1].pk)}, [second]),
        ({"supplier": "Beta Oils, Inc", "bank": str(banks[0].pk)}, []),
    )
    # Each of them.
    for filters, wanted in cases:
        # Same LCs.
        assert ids(client, "lcs", filters) == wanted, filters


@pytest.mark.parametrize(
    ("stored", "note"), [("onHold", "On hold"), ("cancelled", "Cancelled"), ("draft", "")]
)
def test_parked_drafts_are_in_the_lc_export(trades, make_user, stored, note):
    """The export has the drafts the screen shows: status Draft, with a note when on hold or cancelled."""
    # One draft.
    lc_for(trades[0], Bank.objects.create(name="Test Bank P", swift_code="TESTPXXX"), stored)
    # Import-Export works on LCs.
    client = client_for(make_user(Role.IMPORT_EXPORT))
    # The filter of the screen finds it as a draft.
    table = table_of(client, "/api/exports/lcs", {"status": "Draft"})
    # Status and note.
    assert (column_of(table, "Status"), column_of(table, "Note")) == (["Draft"], [note or None])


def test_audit_export_takes_the_screen_filters(trades, make_user):
    """Person, area, kind and search give the rows the audit screen shows."""
    # Who acts.
    user = make_user(Role.TRADE)
    # A change on the first trade and an action of the system on the second.
    change = Change("Set the issue date to 2027-01-05", "Issue date", "2027-01-01", "2027-01-05")
    # One row.
    record_action(user, "TEST", trades[0], change)
    # One row.
    record_action(None, "TEST", trades[1], "Did a test")
    # Reader.
    client = client_for(make_user(Role.AUDIT))
    # Filters and the actions they leave.
    cases = (
        ({"who": "System"}, ["Did a test"]),
        ({"ref": f"T-{trades[0].pk}"}, ["Set the issue date to 05 Jan 2027"]),
        ({"ref": "Trades"}, ["Did a test", "Set the issue date to 05 Jan 2027"]),
        ({"edits": "edits"}, ["Set the issue date to 05 Jan 2027"]),
        ({"q": "05 jan"}, ["Set the issue date to 05 Jan 2027"]),
        ({"q": "did", "edits": "edits"}, []),
    )
    # Each of them.
    for filters, wanted in cases:
        # Same rows.
        assert column_of(table_of(client, "/api/exports/audit", filters), "What") == wanted, filters


@pytest.mark.parametrize(("view", "keys"), [("trades", TRADE_KEYS), ("lcs", LC_KEYS)])
def test_unknown_filters_are_refused(api, view, keys):
    """A filter the screen does not have, or a value not in its list, is refused with a plain message."""
    # An unknown key, and an unknown value of the first, listed, key.
    for filters in ({"colour": "red"}, {keys[0]: "9"}):
        # Refused.
        assert api[0].post(f"/api/exports/{view}", {"filters": filters}, format="json").status_code == 422
