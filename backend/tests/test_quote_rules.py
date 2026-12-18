"""Module: tests / who may approve an allocation, and rates, currency and charges of a quote.
Whoever entered, changed or submitted may not approve; basis points become percent; a quote that is not
in US dollars waits for its USD value; cost values stay hidden from the trade team. Made-up data only.
Scope: SOW step 4; BRD S4-A06, S4-F04, S5-F10, S6-A06, P-M21; defaults Q-S4-A06-1, Q-S4-F04-1,
       Q-S5-F10-1, Q-P-M21-1, Q-S6-A06-1
"""

from decimal import Decimal

import pytest

from apps.core.roles import Role
from apps.financing.models import BankQuote
from apps.financing.quotes import on_bank_quote
from apps.financing.terms import from_reading, margin, rate
from apps.trades.currency import currency_in
from apps.trades.values import currency_of
from tests.helpers import client_for
from tests.test_step_4 import (  # noqa: F401 - fixtures used by name
    act,
    allocate,
    at_step_4,
    financing,
    reply,
    world,
)


def edit(world, key: str, value: str, who: str = "a"):  # noqa: F811 - plain argument
    """Purpose:  Type one value of bank A's quote.
    Inputs:   world - the Step 4 world; key - quote key; value - typed text; who - which client.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One command.
    body = {"type": "editQuote", "bank": str(world["bank"].pk), "key": key, "value": value}
    # Sent.
    return act(world[who], world["trade"], body)


@pytest.mark.parametrize("change", ["quote", "split"])
def test_editor_cannot_approve(at_step_4, make_user, change):  # noqa: F811 - fixture
    """The user who changed a quote or the split may not approve, even when another user submitted."""
    # Full allocation by user A.
    allocate(at_step_4, 5000)
    # User B changes one value.
    if change == "quote":
        # A quote value.
        edit(at_step_4, "tenorDays", "180", who="b")
    else:
        # The split, within the tolerance.
        split = {"type": "setAllocation", "bank": str(at_step_4["bank"].pk), "qty": 5010}
        # Changed.
        act(at_step_4["b"], at_step_4["trade"], split)
    # User A submits.
    assert act(at_step_4["a"], at_step_4["trade"], {"type": "submitAllocation"}).status_code == 200
    # User B may not approve.
    refused = act(at_step_4["b"], at_step_4["trade"], {"type": "approveAllocation"})
    # Four eyes.
    assert (refused.status_code, refused.json()["code"]) == (409, "SAME_USER")
    # A third Treasury user may.
    third = client_for(make_user(Role.TREASURY))
    # Approved.
    assert act(third, at_step_4["trade"], {"type": "approveAllocation"}).status_code == 200


@pytest.mark.parametrize(
    ("text", "percent"),
    [
        ("45 bps", "0.4500"),
        ("45 basis points p.a.", "0.4500"),
        ("0.45% p.a.", "0.4500"),
        ("45 bps (0.45%)", "0.4500"),
        ("0.45", "0.4500"),
        ("1 1/2", "1.0000"),
        ("USD 2,500 flat", None),
    ],
)
def test_confirmation_cost_in_percent(text, percent):
    """Basis points become percent per year; an amount of money is not a rate (Q-S4-F04-1)."""
    # Read value.
    assert rate(text) == (Decimal(percent) if percent else None)


def test_margin_keeps_its_unit():
    """A margin without a unit is in basis points; one marked as a percent keeps its scale."""
    # Three ways to write a quarter percent.
    assert {margin("25"), margin("25 bps"), margin("0.25 percent")} == {Decimal("0.2500")}


def test_typed_basis_points_are_converted(at_step_4):  # noqa: F811 - fixture
    """Treasury types 45 bps on the quote and the screen shows 0.45 percent."""
    # Full allocation.
    allocate(at_step_4, 5000)
    # Typed in basis points.
    answer = edit(at_step_4, "confPct", "45 bps").json()
    # Shown in percent.
    assert answer["financing"]["quotes"][str(at_step_4["bank"].pk)]["confPct"] == 0.45


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("THB 41,500 per MT", "THB"),
        ("1,174.00 MYR PMT", "MYR"),
        ("1174 usd/mt", "USD"),
        ("US$ 1,174", "USD"),
        ("$ 1,174", None),
        ("1,174 per MT", None),
        ("1,174 per MT, CAD at sight", None),
        ("CAD 1,600 per MT", "CAD"),
        ("XYZ 1,174", None),
    ],
)
def test_any_iso_currency_is_recognised(text, code):
    """Every ISO 4217 code is read; an unknown or missing currency stays unknown (Q-S5-F10-1)."""
    # Asked directly: unknown stays unknown. Asked with a default: the default fills the gap.
    assert (currency_in(text), currency_of(text)) == (code, code or "USD")


def test_quote_currency_and_charge_are_read():
    """The charge wording is kept, and a currency other than USD wins over a stated USD."""
    # Values of a reply.
    terms = from_reading({"quote_currency": "USD", "charges": "Handling EUR 250 per LC"})
    # Kept as written; nothing converted.
    assert (terms["currency"], terms["charge_text"], terms["remarks"], terms["charge_usd"]) == (
        "EUR",
        "Handling EUR 250 per LC",
        "Handling EUR 250 per LC",
        None,
    )


def test_quote_in_another_currency_waits_for_usd(at_step_4):  # noqa: F811 - fixture
    """Submission is blocked until Treasury records the USD value and the wording is in the remarks."""
    # Client and trade.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], at_step_4["bank"]
    # Quantity.
    act(client, trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # The bank quotes a charge in euro.
    on_bank_quote(
        reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1", "charges": "Minimum EUR 250 per LC"})
    )
    # Terms the bank did not give.
    edit(at_step_4, "refRate", "SOFR")
    # Typed by Treasury.
    edit(at_step_4, "validUntil", "2999-12-31")
    # Screen values.
    shown = financing(client, trade)["quotes"][str(bank.pk)]
    # Currency and wording, no USD value.
    assert (shown["currency"], shown["chargeText"], shown["chargeUsd"]) == (
        "EUR",
        "Minimum EUR 250 per LC",
        None,
    )
    # Blocked, and the message says what to do.
    blocked = act(client, trade, {"type": "submitAllocation"})
    # USD value asked for.
    assert blocked.status_code == 409 and "in USD" in blocked.json()["detail"]
    # USD value typed, but the wording removed from the remarks.
    assert (edit(at_step_4, "chargeUsd", "275").status_code, edit(at_step_4, "remarks", "").status_code) == (
        200,
        200,
    )
    # Still blocked.
    assert "remarks" in act(client, trade, {"type": "submitAllocation"}).json()["detail"]
    # Wording back.
    edit(at_step_4, "remarks", "Bank wrote: minimum EUR 250 per LC")
    # Submitted.
    assert act(client, trade, {"type": "submitAllocation"}).status_code == 200


def test_costs_hidden_in_the_edit_history(at_step_4):  # noqa: F811 - fixture
    """The trade team sees neither cost values nor their earlier values (Q-S6-A06-1)."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation, and its reply.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Read from the email.
    on_bank_quote(reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-TEST-1"}))
    # New code typed by Treasury.
    edit(at_step_4, "fundingCode", "FC-TEST-2")
    # What the trade team gets.
    quote = financing(at_step_4["trade_user"], at_step_4["trade"])["quotes"][str(at_step_4["bank"].pk)]
    # No value now, and none before; who and when stay.
    assert (quote["fundingCode"], quote["edits"]["fundingCode"]["from"]) == (None, None)
    # Editor named.
    assert quote["edits"]["fundingCode"]["by"]
    # Treasury sees the earlier value.
    full = financing(at_step_4["a"], at_step_4["trade"])["quotes"][str(at_step_4["bank"].pk)]
    # As read from the reply.
    assert full["edits"]["fundingCode"]["from"] == "FC-TEST-1"
    # One stored quote.
    assert BankQuote.objects.count() == 1
