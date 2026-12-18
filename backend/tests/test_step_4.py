"""Module: tests / Step 4 financing through the API.
The Financing Request starts when Step 3 is approved; Treasury adds banks, splits the quantity,
sends RFQs and confirms quotes; one Treasury user submits and a different one approves, which moves
the trade to Step 5; returning and reopening open the allocation again. Bank replies are matched by
thread or RFQ reference. Every value here is made up for testing.
Scope: SOW step 4; BRD S4-A01..S4-A08; defaults Q9, Q-S4-A04-1, Q-S4-A06-1, Q-S4-F03-1, Q-S4-F08-1
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.core.roles import Role
from apps.extraction.models import ExtractedField, Extraction
from apps.financing import records
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.financing.quotes import on_bank_quote
from apps.mailbox.models import DocumentKind, InboundEmail, OutboundEmail
from apps.masters.models import AppSetting, Bank
from apps.trades import steps
from apps.trades.models import Stage, Trade
from apps.vessels.models import VesselNomination

# Made-up bank contact address.
BANK_MAIL = "rfq@bank-a.example"


def act(client, trade, body: dict):
    """Purpose:  Send one command for a trade.
    Inputs:   client; trade; body - the command.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One POST.
    return client.post(f"/api/trades/{trade.pk}/actions", body, format="json")


def signed_in(user) -> APIClient:
    """Purpose:  An API client signed in as a user.
    Inputs:   user - the user.
    Output:   the client.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Session sign-in.
    client = APIClient()
    # Signed in.
    client.force_login(user)
    # Ready.
    return client


@pytest.fixture
def world(make_user):
    """Purpose:  Two Treasury users, a Trade user, two banks and a trade waiting at Step 3.
    Inputs:   make_user - fixture.
    Output:   dict with "a", "b" (Treasury clients), "trade_user", "trade", "bank", "bank2".
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Banks from the Bank Master; the first is set up for RFQs.
    bank = Bank.objects.create(name="Test Bank A", rfq_email=BANK_MAIL, rfq_template="rfq")
    # A new installation has no RFQ wording, so the shared one is written first.
    AppSetting.objects.filter(key__in=("rfq_subject_template", "rfq_body_template")).update(value="Quote")
    # Second bank with no RFQ set-up.
    bank2 = Bank.objects.create(name="Test Bank B")
    # 5,000 MT with 2 percent tolerance.
    trade = Trade.objects.create(
        stage=Stage.VESSEL, quantity_mt=Decimal(5000), tolerance="+/- 2%", contract_reference="TST-SC-9"
    )
    # Approved vessel.
    VesselNomination.objects.create(trade=trade, vessel_name="MT TEST STAR", status="approved")
    # Everyone the tests need.
    return {
        "a": signed_in(make_user(Role.TREASURY)),
        "b": signed_in(make_user(Role.TREASURY)),
        "trade_user": signed_in(make_user(Role.TRADE)),
        "trade": trade,
        "bank": bank,
        "bank2": bank2,
    }


@pytest.fixture
def at_step_4(world, monkeypatch):
    """Purpose:  The world with Step 3 approved through the API (Step 3's own checks stubbed).
    Inputs:   world, monkeypatch - fixtures.
    Output:   the world.
    Errors:   AssertionError when the approval fails.
    Security: test data only.
    Scope:    tooling
    """
    # Only Step 3's readiness is stubbed, and only in this test.
    monkeypatch.setattr(steps.RULES[3], "ready", lambda _trade: [])
    # Trade team approves the vessel.
    assert act(world["trade_user"], world["trade"], {"type": "approveStep", "step": 3}).status_code == 200
    # Ready.
    return world


def financing(client, trade) -> dict:
    """Purpose:  The financing block of the trade screen.
    Inputs:   client; trade.
    Output:   the Financing dict or None.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One GET.
    return client.get(f"/api/trades/{trade.pk}").json()["financing"]


def allocate(world, qty: int, valid: str = "2999-12-31") -> None:
    """Purpose:  Treasury user A puts bank A on the allocation with a quantity and a full quote.
    Inputs:   world; qty - MT; valid - quote validity date.
    Output:   none.
    Errors:   AssertionError when a call fails.
    Security: test data only.
    Scope:    tooling
    """
    # Client, trade and bank id.
    client, trade, bank = world["a"], world["trade"], str(world["bank"].pk)
    # Commands in order.
    for body in (
        {"type": "addAllocationBank", "bank": bank},
        {"type": "setAllocation", "bank": bank, "qty": qty},
        {"type": "editQuote", "bank": bank, "key": "fundingCode", "value": "FC-TEST-1"},
        {"type": "editQuote", "bank": bank, "key": "confPct", "value": "0.5%"},
        {"type": "editQuote", "bank": bank, "key": "refRate", "value": "SOFR"},
        {"type": "editQuote", "bank": bank, "key": "validUntil", "value": valid},
    ):
        # Each succeeds.
        assert act(client, trade, body).status_code == 200


def test_request_created_on_step_3_approval(at_step_4):
    """Approving the vessel creates one Financing Request, shown open; a second run makes no other."""
    # Trade and block.
    trade = at_step_4["trade"]
    # Run the hook again: still one request.
    records.create_on_vessel_approval(trade, None)
    # One request at Step 4.
    assert (FinancingRequest.objects.filter(trade=trade).count(), Trade.objects.get().stage) == (
        1,
        "financing",
    )
    # Screen block.
    block = financing(at_step_4["a"], trade)
    # Linked to the contract and vessel.
    assert (block["status"], block["vessel"], block["contractNo"], block["banks"]) == (
        "open",
        "MT TEST STAR",
        "TST-SC-9",
        [],
    )


def test_set_allocation_and_checks(at_step_4):
    """A whole quantity for an active bank is kept; fractions and unknown banks are refused (422)."""
    # Client and trade.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], str(at_step_4["bank"].pk)
    # Whole MT.
    assert act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 3000}).status_code == 200
    # Fraction refused.
    assert act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 2.5}).status_code == 422
    # Unknown bank refused.
    assert act(client, trade, {"type": "setAllocation", "bank": "99999", "qty": 1}).status_code == 422
    # Shown on screen.
    assert financing(client, trade)["alloc"] == {bank: 3000.0}


def test_wrong_role_gets_403(at_step_4):
    """A Trade team user cannot change the allocation."""
    # Trade user.
    body = {"type": "setAllocation", "bank": str(at_step_4["bank"].pk), "qty": 5000}
    # Refused.
    assert act(at_step_4["trade_user"], at_step_4["trade"], body).status_code == 403


def test_submit_refused_outside_tolerance(at_step_4):
    """A split outside 5,000 MT plus or minus 2 percent cannot be submitted."""
    # 4,000 MT is under 4,900.
    allocate(at_step_4, 4000)
    # Refused with the band.
    response = act(at_step_4["a"], at_step_4["trade"], {"type": "submitAllocation"})
    # 409 naming the range.
    assert response.status_code == 409 and "between 4,900 and 5,100" in response.json()["detail"]


def test_submit_needs_funding_code_and_valid_quote(at_step_4):
    """A line without a funding code, or with an expired quote, cannot be submitted."""
    # Client, trade and bank id.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], str(at_step_4["bank"].pk)
    # Quantity only.
    act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 5000})
    # No funding code yet.
    assert "funding code" in act(client, trade, {"type": "submitAllocation"}).json()["detail"]
    # Code given, but the quote expired.
    allocate(at_step_4, 5000, valid=(date.today() - timedelta(days=1)).isoformat())
    # Refused for the expired quote.
    assert "validity" in act(client, trade, {"type": "submitAllocation"}).json()["detail"]


def test_same_user_cannot_approve_second_user_can(at_step_4):
    """The submitter's approval is refused; a second Treasury user approves and Step 5 opens."""
    # Trade.
    trade = at_step_4["trade"]
    # A enters and submits.
    allocate(at_step_4, 5050)
    # Submitted.
    assert act(at_step_4["a"], trade, {"type": "submitAllocation"}).status_code == 200
    # Same user refused.
    assert act(at_step_4["a"], trade, {"type": "approveAllocation"}).status_code == 409
    # A plain approveStep 4 obeys the same rule.
    assert act(at_step_4["a"], trade, {"type": "approveStep", "step": 4}).status_code == 409
    # Second user approves.
    response = act(at_step_4["b"], trade, {"type": "approveAllocation"})
    # Step 5 opens and the block shows the approval.
    assert (response.status_code, response.json()["current"], response.json()["financing"]["status"]) == (
        200,
        5,
        "approved",
    )


def test_return_and_reopen_open_the_allocation(at_step_4):
    """A returned allocation is open again with its reason; a reopened one goes back to Step 4."""
    # Trade.
    trade, bank = at_step_4["trade"], str(at_step_4["bank"].pk)
    # Submit, return.
    allocate(at_step_4, 5000)
    # Submitted, then changes refused.
    act(at_step_4["a"], trade, {"type": "submitAllocation"})
    # Locked while waiting.
    assert act(at_step_4["a"], trade, {"type": "setAllocation", "bank": bank, "qty": 1}).status_code == 409
    # Returned with a reason.
    block = act(at_step_4["b"], trade, {"type": "returnAllocation", "reason": "Check the split"}).json()
    # Open again.
    assert (block["financing"]["status"], block["financing"]["returnReason"]) == ("open", "Check the split")
    # Submit and approve, then reopen.
    act(at_step_4["a"], trade, {"type": "submitAllocation"})
    # Approved by B.
    act(at_step_4["b"], trade, {"type": "approveAllocation"})
    # Reopened.
    block = act(at_step_4["b"], trade, {"type": "reopenAllocation", "reason": "Bank declined"}).json()
    # Step 4 open and unlocked.
    assert (block["current"], block["financing"]["status"]) == (4, "open")
    # Changes are accepted again.
    assert act(at_step_4["a"], trade, {"type": "setAllocation", "bank": bank, "qty": 4950}).status_code == 200


def test_reopen_step_4_unlocks(at_step_4):
    """reopenStep 4 on an approved allocation unlocks it too."""
    # Trade.
    trade = at_step_4["trade"]
    # Approved by two users.
    allocate(at_step_4, 5000)
    # Submit.
    act(at_step_4["a"], trade, {"type": "submitAllocation"})
    # Approve.
    act(at_step_4["b"], trade, {"type": "approveAllocation"})
    # Reopen through the step engine.
    act(at_step_4["b"], trade, {"type": "reopenStep", "step": 4, "reason": "Change"})
    # Open again.
    assert FinancingRequest.objects.get().status != FinancingRequest.Status.APPROVED


def rfq_body(to: str) -> dict:
    """Purpose:  A sendRfq command for bank A with the given To line.
    Inputs:   to - the To addresses.
    Output:   the command body (bank id filled by the caller).
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # EmailDraft as the screen sends it.
    return {
        "type": "sendRfq",
        "email": {"to": to, "cc": "", "subject": "RFQ TST-SC-9", "body": "Please quote.", "attachments": []},
    }


def test_send_rfq_queues_one_email(at_step_4):
    """sendRfq queues the email the user saw; a bad address queues nothing (422)."""
    # Client, trade, bank.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], str(at_step_4["bank"].pk)
    # Quantity first.
    act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 5000})
    # Bad address.
    assert act(client, trade, rfq_body("not-an-address") | {"bank": bank}).status_code == 422
    # Nothing queued.
    assert not OutboundEmail.objects.exists()
    # Good draft.
    block = act(client, trade, rfq_body(BANK_MAIL) | {"bank": bank}).json()["financing"]
    # One RFQ email to the bank, shown as sent.
    email = OutboundEmail.objects.get()
    # Checked.
    assert (email.purpose, email.to_addresses, email.status, block["rfq"][bank]) == (
        "rfq",
        BANK_MAIL,
        "queued",
        "sent",
    )


def test_bank_without_rfq_setup_is_refused(at_step_4):
    """A bank with no contact address or template in the Bank Master gets no RFQ (409)."""
    # Client, trade, bank B.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], str(at_step_4["bank2"].pk)
    # Quantity.
    act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 5000})
    # Refused.
    assert act(client, trade, rfq_body(BANK_MAIL) | {"bank": bank}).status_code == 409


def reply(subject: str, values: dict[str, str]) -> Extraction:
    """Purpose:  A made-up bank reply and its reading.
    Inputs:   subject - reply subject; values - field key to value.
    Output:   the reading.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The email.
    email = InboundEmail.objects.create(
        graph_message_id=f"msg-{subject}", sender=BANK_MAIL, subject=subject, received_at=datetime.now(UTC)
    )
    # The reading.
    reading = Extraction.objects.create(email=email, kind=DocumentKind.BANK_QUOTE, reader="email_body")
    # Fields.
    for position, (key, value) in enumerate(values.items()):
        # One field.
        ExtractedField.objects.create(
            extraction=reading, key=key, label=key, position=position, extracted_value=value, confidence=0.9
        )
    # Done.
    return reading


def test_bank_reply_matched_by_reference_and_thread(at_step_4):
    """A reply carrying the RFQ reference is stored on that bank's line; an unknown one is not."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Reply with the reference.
    request = on_bank_quote(
        reply(
            f"RE: RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1", "margin_bps": "25", "tenor_days": "180"}
        )
    )
    # The stored quote.
    quote = BankQuote.objects.get(allocation__request=request)
    # Stored as read; 25 bps is 0.25 percent.
    assert (quote.funding_code, quote.margin_pct, quote.tenor_days) == ("FC-1", Decimal("0.2500"), 180)
    # Unmatched reply.
    assert on_bank_quote(reply("Rates for you", {"funding_code": "FC-2"})) is None
    # Shown as received from email.
    shown = financing(at_step_4["a"], trade)["quotes"][str(bank.pk)]
    # Checked.
    assert (shown["source"], shown["fundingCode"], shown["marginPct"]) == ("email", "FC-1", 0.25)


def test_edit_quote_keeps_history_and_remove_keeps_record(at_step_4):
    """An edit keeps the value as read; removing a bank keeps its line and quote."""
    # Trade and bank.
    trade, bank = at_step_4["trade"], at_step_4["bank"]
    # Bank on the allocation, then its reply.
    act(at_step_4["a"], trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Reply read with a funding code.
    on_bank_quote(reply(f"RFQ-{trade.pk}-{bank.pk}", {"funding_code": "FC-1"}))
    # Edited twice.
    for code in ("FC-9", "FC-10"):
        # One edit each.
        body = {"type": "editQuote", "bank": str(bank.pk), "key": "fundingCode", "value": code}
        # Kept.
        block = act(at_step_4["a"], trade, body).json()["financing"]["quotes"][str(bank.pk)]
    # The value shown is the latest; the history keeps the value as read.
    assert (block["fundingCode"], block["edits"]["fundingCode"]["from"]) == ("FC-10", "FC-1")
    # Removed.
    act(at_step_4["a"], trade, {"type": "removeAllocationBank", "bank": str(bank.pk)})
    # Kept, not deleted.
    assert (BankAllocation.objects.filter(active=False).count(), BankQuote.objects.count()) == (1, 1)
