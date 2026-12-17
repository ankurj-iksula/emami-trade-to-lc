"""Module: tests / steps 1 and 2 end to end.
A Trade Confirmation email becomes a trade; the Trade team confirms it; the Sales Contract email
links to it, is compared field by field, and is approved once the variance is accepted.
Scope: SOW steps 1-2
"""

from decimal import Decimal
from pathlib import Path

import pytest

from apps.core.errors import AccessDenied, ValidationFailed
from apps.core.roles import Role
from apps.mailbox.models import InboundEmail
from apps.trades import confirmation as tc_service
from apps.trades import contract as sc_service
from apps.trades.models import ReconciliationLine, ReviewStatus, Stage, Trade

# Folder of made-up test documents.
DATA = Path(__file__).parent / "data"
# Made-up Trade Confirmation body in "Label: value" lines.
TC_BODY = (DATA / "trade_confirmation.txt").read_text(encoding="utf-8")

# Made-up Sales Contract body; origin differs on purpose.
SC_BODY = (DATA / "sales_contract.txt").read_text(encoding="utf-8")


@pytest.fixture
def confirmed_trade(mail_world, make_user):
    """Purpose:  A trade whose Trade Confirmation arrived by email and was confirmed.
    Inputs:   mail_world, make_user - fixtures.
    Output:   (trade, trade team user).
    Errors:   none.
    Security: test data only.
    Scope:    SOW step 1
    """
    # Confirmation email arrives.
    mail_world["drop"]("Trade confirmation TST-TC-001", TC_BODY)
    # Intake reads and processes it.
    mail_world["intake"].poll()
    # The new trade.
    trade = Trade.objects.get(tc_reference="TST-TC-001")
    # Trade team confirms.
    user = make_user(Role.TRADE)
    # Confirm step 1.
    tc_service.confirm(trade.confirmation, user)
    # Fresh copy.
    trade.refresh_from_db()
    # Trade and user.
    return trade, user


def test_trade_confirmation_email_creates_pending_trade(mail_world):
    """A TC email becomes a trade at stage 1 with a pending confirmation."""
    # Email arrives.
    mail_world["drop"]("Trade confirmation TST-TC-001", TC_BODY)
    # One new email stored.
    assert mail_world["intake"].poll() == 1
    # The email was classified and linked.
    assert InboundEmail.objects.get().status == InboundEmail.Status.LINKED
    # One trade waiting for review.
    trade = Trade.objects.get()
    # Stage 1 and pending.
    assert (trade.stage, trade.confirmation.status) == (Stage.CONFIRMATION, ReviewStatus.PENDING)


def test_same_email_twice_is_stored_once(mail_world):
    """Polling again does not store or process the same email again."""
    # Email arrives.
    mail_world["drop"]("Trade confirmation TST-TC-001", TC_BODY)
    # First poll stores it.
    mail_world["intake"].poll()
    # Second poll finds nothing new.
    assert mail_world["intake"].poll() == 0


def test_confirm_copies_values_and_moves_to_contract(confirmed_trade):
    """Confirming fills the trade's values and moves it to stage 2."""
    # Confirmed trade.
    trade, _ = confirmed_trade
    # Values from the confirmation.
    assert (trade.quantity_mt, trade.price_per_mt, trade.currency) == (
        Decimal("5000"),
        Decimal("1174.00"),
        "USD",
    )
    # Shipment window read as dates.
    assert (str(trade.shipment_from), str(trade.shipment_to)) == ("2025-08-01", "2025-08-31")
    # Next stage.
    assert trade.stage == Stage.CONTRACT


def test_audit_role_cannot_confirm(mail_world, make_user):
    """Audit users view but cannot confirm."""
    # Email arrives and is processed.
    mail_world["drop"]("Trade confirmation TST-TC-001", TC_BODY)
    # Process.
    mail_world["intake"].poll()
    # Audit user tries to confirm.
    with pytest.raises(AccessDenied):
        # Refused.
        tc_service.confirm(Trade.objects.get().confirmation, make_user(Role.AUDIT))


def test_contract_links_reconciles_and_needs_variance_accepted(confirmed_trade, mail_world):
    """The contract links to the trade, shows the origin variance, and approves after acceptance."""
    # Confirmed trade.
    trade, user = confirmed_trade
    # Contract email arrives.
    mail_world["drop"]("Sales contract ALPHA-520-77", SC_BODY)
    # Process.
    mail_world["intake"].poll()
    # Contract linked to the same trade.
    contract = Trade.objects.get(pk=trade.pk).contract
    # Lines by outcome.
    outcomes = {line.key: line.outcome for line in contract.reconciliation.all()}
    # Quantity and price match despite different wording; origin differs.
    assert (outcomes["quantity"], outcomes["price"], outcomes["origin"]) == ("match", "match", "variance")
    # Arbitration is only in the contract.
    assert outcomes["arbitration"] == "new"
    # Approval is refused while the variance is open.
    with pytest.raises(ValidationFailed):
        # Refused.
        sc_service.approve(contract, user)
    # User accepts the variance.
    sc_service.accept_variance(contract.reconciliation.get(outcome=ReconciliationLine.Outcome.VARIANCE), user)
    # Approval now passes.
    sc_service.approve(contract, user)
    # Trade carries the contract number and moves to the vessel stage.
    trade.refresh_from_db()
    # Contract values won.
    assert (trade.contract_reference, trade.origin, trade.stage) == ("ALPHA-520-77", "Brazil", Stage.VESSEL)
