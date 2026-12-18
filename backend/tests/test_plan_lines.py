"""Module: tests / LC lines: changes until the bank has the application, and what they undo.
Scope: decisions D31, D32, D33; DEV_CHANGES sections 2, 3 and 4
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from importlib import import_module

import pytest
from django.apps import apps as registry
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.financing.models import FundingQuote
from apps.lc.models import LCApplication
from apps.masters.models import Supplier
from apps.plan.models import LCLine
from tests.line_helpers import FAR, add_line, released_line
from tests.plan_helpers import command, do, make_trade, plan  # noqa: F401 - fixture used by name

# One change of every value a user can change, by key; the records are filled in by the test.
CHANGES = {
    "bank": None,
    "supplier": None,
    "trade": None,
    "vessel": "MT TEST MOON",
    "qty": 900,
    "rate": 1200,
    "date": "2026-12-28",
    "payment": {"kind": "sight"},
}


@pytest.fixture
def line(plan) -> LCLine:
    """A line of 1,000 MT at the first bank that finance released."""
    # With its quote and LC draft.
    return released_line(plan["trade"], plan["banks"][0], plan["boss"])


def change(client, line, **changes):
    """Change values of a line."""
    # One action.
    return do(client, type="changeLine", line=str(line.pk), changes=changes)


def after(line) -> tuple[bool, bool, int]:
    """Whether the line has a quote and a go-ahead, and how many LC drafts are live."""
    # Its quote.
    quote = FundingQuote.objects.filter(line=line).first()
    # Drafts on lines.
    drafts = LCApplication.objects.filter(line__isnull=False).exclude(status="cancelled").count()
    # All three.
    return quote is not None, bool(quote and quote.go_ahead_at), drafts


@pytest.mark.parametrize(
    "case",
    [
        ("qty", 990, (True, False, 1)),
        ("rate", 1180, (True, False, 1)),
        ("payment", {"kind": "sight"}, (True, False, 1)),
        ("currency", "EUR", (True, False, 1)),
        ("trade", None, (True, True, 0)),
    ],
)
def test_a_change_undoes_what_it_makes_wrong(plan, line, case):
    """Terms remove the go-ahead; off its trade a line keeps the approved quote, not the draft (D42)."""
    # What changes, and quote, go-ahead and draft after it.
    key, value, expected = case
    # Changed by finance.
    answer = change(plan["finance"], line, **{key: value})
    # Accepted, and the message says what must be done again.
    assert answer.status_code == 200 and ("go-ahead" in answer.json()["message"] or key == "trade")
    # What is left.
    assert after(line) == expected


def test_lc_date_is_for_finance_and_keeps_a_valid_quote(plan, line):
    """Only finance changes the LC date; the go-ahead stays while the quote still covers the date (S4-A02)."""
    # Trade is refused.
    assert change(plan["trade_team"], line, date="2026-12-28").status_code == 403
    # Finance, up to the last day of the quote.
    change(plan["finance"], line, date=FAR.isoformat())
    # Still released.
    assert after(line) == (True, True, 1)
    # A quote that ends earlier.
    FundingQuote.objects.update(valid_until=timezone.localdate())
    # Moved behind it.
    change(plan["finance"], line, date="2998-01-01")
    # Go-ahead gone.
    assert after(line) == (True, False, 1)


@pytest.mark.parametrize("key", list(CHANGES))
def test_nothing_changes_after_the_bank_has_it(plan, line, key):
    """The server refuses a change of every value once the application was given to the bank (D32)."""
    # At the bank.
    LCLine.objects.update(given_on=timezone.localdate())
    # Another record for the keys that name one.
    records = {
        "bank": str(plan["banks"][1].pk),
        "supplier": str(Supplier.objects.create(name="Other Oils").pk),
        "trade": None,
    }
    # One change.
    answer = change(plan["finance"], line, **{key: records.get(key, CHANGES[key])})
    # Refused in plain words.
    assert (answer.status_code, answer.json()["code"]) == (409, "LINE_LOCKED")
    # The reason names the line.
    assert f"LC-{line.pk} was given to the bank" in answer.json()["detail"]


def test_a_line_moves_to_another_trade(plan, line):
    """Moving a line cancels its draft there and makes one on the new trade (S4-F10, S5-M06)."""
    # Another contract of the seller.
    other = make_trade(plan["supplier"], "SC-T-2")
    # Moved by the Trade team.
    shown = change(plan["trade_team"], line, trade=str(other.pk)).json()["lines"][0]
    # On the other trade, still with its go-ahead (D42).
    assert (shown["trade"], shown["state"]) == (str(other.pk), "ready")
    # The old draft stays as a cancelled record.
    assert [(app.trade, app.status) for app in LCApplication.objects.order_by("pk")] == [
        (plan["trade"], "cancelled"),
        (other, "draft"),
    ]


def test_another_supplier_takes_the_line_off_its_trade(plan, line):
    """A trade has one seller, so a line of another supplier becomes free again."""
    # Another supplier.
    other = Supplier.objects.create(name="Other Oils")
    # The change.
    body = {"type": "changeLine", "line": str(line.pk), "changes": {"supplier": str(other.pk)}}
    # The quote was approved for the first supplier, so the user is asked (D42).
    assert do(plan["trade_team"], **body).json()["code"] == "QUOTE_DIFFERS"
    # Confirmed.
    shown = do(plan["trade_team"], **body, confirm=True).json()["lines"][0]
    # Free, with the new supplier.
    assert (shown["trade"], shown["supplier"], shown["state"]) == (None, str(other.pk), "free")


def test_typed_lc_text_is_removed_with_the_terms(plan, line):
    """A text typed in an LC field does not stay behind after the quantity changed (D32; S5-A03)."""
    # Typed by the Trade team.
    body = {"type": "editSwift", "line": str(line.pk), "key": "goods", "value": "1,000 MT of oil"}
    # Accepted.
    assert command(plan["trade_team"], plan["trade"], **body).status_code == 200
    # Another quantity.
    change(plan["trade_team"], line, qty=980)
    # No typed text left.
    assert LCApplication.objects.get(line=line).overrides == {}


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"qty": 0}, "above zero"),
        ({"qty": "-5"}, "above zero"),
        ({"rate": "x"}, "above zero"),
        ({"date": "2026-13-40"}, "as a date"),
        ({"payment": {"kind": "usance"}}, "days"),
        ({"payment": "cad"}, "payment type"),
        ({"vessel": "MT OTHER"}, "vessels of this trade"),
        ({"colour": "red"}, "values of the line"),
        ({}, "values of the line"),
    ],
)
def test_bad_values_are_refused(plan, line, changes, words):
    """A value that cannot be right is refused with a plain message and changes nothing."""
    # One action.
    answer = change(plan["finance"], line, **changes)
    # Plain message.
    assert answer.status_code == 422 and words in answer.json()["detail"]


def test_rights_on_the_plan(plan, line):
    """Audit and Import-Export read the plan and change nothing; plan files are for finance
    (S4-A02).
    """
    # Readers.
    for client in (plan["audit"], plan["desk"]):
        # Read, but no change.
        assert (client.get("/api/plan").status_code, change(client, line, qty=5).status_code) == (200, 403)
    # Trade changes lines, not the plan file.
    assert do(plan["trade_team"], type="useVersion", version="1").status_code == 403
    # An action nobody knows.
    assert do(plan["finance"], type="dropTable").status_code == 422


def test_lines_are_suggested_to_their_trade(plan):
    """A free line of the trade's supplier is offered on the trade; one of another supplier is not
    (S4-A01).
    """
    # Free lines.
    mine = add_line(None, plan["banks"][0], supplier=plan["supplier"])
    # Of another supplier.
    add_line(None, plan["banks"][0], supplier=Supplier.objects.create(name="Other Oils"))
    # The trade screen.
    shown = plan["trade_team"].get(f"/api/trades/{plan['trade'].pk}").json()
    # Only the first.
    assert [item["id"] for item in shown["suggestedLines"]] == [str(mine.pk)]


@pytest.mark.parametrize("stage", ["confirmation", "contract", "vessel"])
def test_finance_works_while_earlier_steps_are_open(plan, stage):
    """Quote, go-ahead and draft work before Steps 1 to 3 are done; the LC documents wait
    (D33; S4-W01, S5-A01).
    """
    # A trade in an early step.
    trade = make_trade(plan["supplier"], f"SC-{stage}", stage=stage)
    # Its line.
    line = add_line(trade, plan["banks"][0], 2000)
    # The quote.
    part = {"parts": {"conf": {"bank": "B", "rate": "1%"}}, "validUntil": FAR.isoformat()}
    # Typed.
    typed = command(plan["finance"], trade, type="saveQuote", line=str(line.pk), **part)
    # Released.
    released = command(plan["finance"], trade, type="giveGoAhead", lines=[str(line.pk)])
    # Both accepted.
    assert (typed.status_code, released.status_code) == (200, 200)
    # Documents are refused, and the reason names the open step.
    answer = command(plan["trade_team"], trade, type="generatePack", line=str(line.pk))
    # Plain words.
    assert answer.status_code == 409 and "is not approved" in answer.json()["detail"]


def test_plan_queries_stay_constant_when_lines_grow(plan):
    """Ten lines need as many queries as two."""

    def count(lines: int) -> int:
        """Queries of the plan screen after adding some lines."""
        # Added, each on its own trade.
        for number in range(lines):
            # Trade and line.
            released_line(make_trade(plan["supplier"], f"N{lines}-{number}"), plan["banks"][0], plan["boss"])
        # Recorded.
        with CaptureQueriesContext(connection) as queries:
            # The screen.
            plan["finance"].get("/api/plan")
        # Number.
        return len(queries)

    # The same number.
    assert count(2) == count(8)


@pytest.mark.parametrize(
    ("status", "sent", "state"),
    [
        ("sent", True, "given"),
        ("issued", True, "issued"),
        ("onHold", False, "draft"),
        ("onHold", True, "given"),
        ("submitted", False, "submitted"),
    ],
)
def test_old_lcs_get_their_own_line(plan, status, sent, state):
    """An LC made before the LC plan keeps its values on a line; one at the bank stays locked."""
    # As the old version stored it.
    old = LCApplication.objects.create(
        trade=plan["trade"],
        bank=plan["banks"][0],
        status=status,
        quantity_mt=1000,
        amount=1_174_000,
        tenor_days=90,
        sent_at=timezone.now() if sent else None,
    )
    # The step.
    import_module("apps.lc.migrations.0010_lines_for_old_lcs_auto").make_lines(registry, None)
    # As stored now.
    old.refresh_from_db()
    # State and lock.
    assert (old.status, old.line.given_on is not None) == (state, sent)
    # Values of the line.
    assert (old.line.trade, old.line.rate, old.line.payment_days) == (plan["trade"], 1174, 90)
