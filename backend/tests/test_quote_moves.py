"""Module: tests / an approved funding quote on another trade.
It can move until the application is given to the bank; the user confirms what is different. Made-up values.
Scope: decision D42; DEV_CHANGES section 0
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

import pytest
from django.utils import timezone

from apps.core.models import AuditEntry
from apps.financing.models import FundingQuote
from apps.lc.models import LCApplication
from apps.plan.models import LCLine
from apps.trades import steps
from tests.line_helpers import add_line, add_quote, released_line
from tests.plan_helpers import command, do, make_trade, plan  # noqa: F401 - fixture used by name


@pytest.fixture
def line(plan):
    """A released line of 2,000 MT, the whole first contract, with its LC draft."""
    # At the first bank.
    return released_line(plan["trade"], plan["banks"][0], plan["boss"], qty=2000)


@pytest.fixture
def other(plan):
    """A line with the same terms on another contract, without a quote."""
    # The second contract.
    return add_line(make_trade(plan["supplier"], "SC-T-2"), plan["banks"][0], 2000)


def move(client, line, to, **extra):
    """Move the quote of one line to another."""
    # One action on the plan.
    return do(client, type="moveQuote", line=str(line.pk), to=str(to.pk), **extra)


def live_drafts() -> set[int]:
    """Lines with an LC draft that is not cancelled."""
    # Their ids.
    return set(LCApplication.objects.exclude(status="cancelled").values_list("line_id", flat=True))


def test_same_terms_move_at_once_and_stay_approved(plan, line, other):
    """The quote goes to the other trade with its go-ahead; the first trade has none (D42)."""
    # Moved by the Trade team.
    answer = move(plan["trade_team"], line, other)
    # Accepted.
    assert answer.status_code == 200, answer.json()
    # On the other line, still approved.
    quote = FundingQuote.objects.get()
    # One quote only.
    assert quote.line == other and quote.go_ahead_at is not None
    # The other line has an LC draft now.
    assert other.pk in live_drafts()
    # The first line waits for a quote again.
    states = {item["id"]: item["state"] for item in plan["finance"].get("/api/plan").json()["lines"]}
    # Each line.
    assert states == {str(line.pk): "quote", str(other.pk): "ready"}
    # In the history of both lines.
    assert AuditEntry.objects.filter(action="QUOTE_MOVED").count() == 2


def test_other_terms_are_shown_and_confirmed(plan, line, other):
    """Finance sees what is different and keeps the approval; nothing happens before that (D42)."""
    # Another bank and amount.
    LCLine.objects.filter(pk=other.pk).update(bank=plan["banks"][1], quantity_mt=1000)
    # Not confirmed.
    answer = move(plan["finance"], line, other)
    # Both differences are named.
    assert (answer.status_code, answer.json()["code"]) == (409, "QUOTE_DIFFERS")
    # In plain words.
    for words in ("LC bank: Alpha Bank, now Beta Bank", "amount: USD 2,348,000.00, now USD 1,174,000.00"):
        # In the question.
        assert words in answer.json()["detail"]
    # Nothing moved.
    assert FundingQuote.objects.get().line == line
    # Confirmed by finance.
    assert move(plan["finance"], line, other, confirm=True).status_code == 200
    # Moved and approved.
    assert FundingQuote.objects.get().line == other and FundingQuote.objects.get().go_ahead_at


def test_trade_team_moves_the_quote_but_not_the_approval(plan, line, other):
    """When the terms differ and the Trade team confirms, finance must release the quote again (D42)."""
    # Another amount.
    LCLine.objects.filter(pk=other.pk).update(quantity_mt=1500)
    # Confirmed by the Trade team.
    assert move(plan["trade_team"], line, other, confirm=True).status_code == 200
    # Moved without the approval.
    assert FundingQuote.objects.get().line == other and FundingQuote.objects.get().go_ahead_at is None


def test_a_quote_that_would_be_replaced_is_named(plan, line, other):
    """The target's own quote is lost only after the user confirmed it (D42)."""
    # Its own quote.
    add_quote(other, rate="0.99%")
    # Asked.
    assert "will be replaced" in move(plan["finance"], line, other).json()["detail"]
    # Confirmed.
    move(plan["finance"], line, other, confirm=True)
    # The moved one is left.
    assert FundingQuote.objects.get().parts["conf"]["rate"] == "0.45%"


@pytest.mark.parametrize(
    "case",
    [
        ("line", {"given_on": "today"}, "was given to the bank"),
        ("other", {"given_on": "today"}, "was given to the bank"),
        ("other", {"payment_kind": "cad"}, "is CAD"),
        ("other", {"bank": None}, "Missing: LC bank"),
        ("quote", {"valid_until": "2020-01-01"}, "ended on 2020-01-01"),
    ],
)
def test_a_move_that_cannot_be_right_is_refused(plan, line, other, case):
    """Nothing moves from or to a line at the bank, to a CAD or incomplete one, or with an ended quote."""
    # What is changed before, and the reason.
    which, columns, words = case
    # Today where it is needed.
    values = {key: timezone.localdate() if value == "today" else value for key, value in columns.items()}
    # Records by name.
    rows = {
        "line": LCLine.objects.filter(pk=line.pk),
        "other": LCLine.objects.filter(pk=other.pk),
        "quote": FundingQuote.objects.all(),
    }
    # Changed.
    rows[which].update(**values)
    # Even when confirmed.
    answer = move(plan["finance"], line, other, confirm=True)
    # Plain words.
    assert answer.status_code == 409 and words in answer.json()["detail"]
    # Where it was.
    assert FundingQuote.objects.get().line == line


def test_audit_and_desk_cannot_move_a_quote(plan, line, other):
    """Only roles that change the plan can move a quote."""
    # Readers.
    for client in (plan["audit"], plan["desk"]):
        # Refused.
        assert move(client, line, other).status_code == 403


def test_a_moved_quote_opens_step_4_again(plan, line, other):
    """The trade that lost its quote goes back to Step 4, with the reason in the history (D42)."""
    # Step 4 completed.
    assert command(plan["finance"], plan["trade"], type="approveStep", step=4).status_code == 200
    # Moved.
    assert move(plan["finance"], line, other).status_code == 200
    # Read again.
    plan["trade"].refresh_from_db()
    # Step 4 is open.
    assert steps.current_step(plan["trade"]) == 4
    # With its reason.
    entry = AuditEntry.objects.get(action="STEP_REOPENED")
    # The line is named.
    assert f"LC-{line.pk}" in entry.note


def test_a_line_takes_its_quote_to_another_trade(plan, line):
    """Moving the line keeps the go-ahead when the terms are the same, and asks when they are not (D42)."""
    # Another commodity on another contract, same seller.
    same = make_trade(plan["supplier"], "SC-T-3")
    # Moved.
    body = {"type": "linkLines", "trade": str(same.pk), "lines": [str(line.pk)]}
    # Linking needs a free line, so it is taken off first.
    do(plan["trade_team"], type="changeLine", line=str(line.pk), changes={"trade": None})
    # Linked.
    assert do(plan["trade_team"], **body).status_code == 200
    # Still approved, with a draft on the new trade.
    assert FundingQuote.objects.get().go_ahead_at and live_drafts() == {line.pk}
