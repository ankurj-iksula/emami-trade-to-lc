"""Module: tests / points of the last review around LC lines, LC documents and the bank.
Each test names what went wrong before. Every value is made up.
Scope: decisions D32, D34, D35, D36; DEV_CHANGES sections 2 to 6
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.extraction.models import Extraction
from apps.financing.models import FundingQuote
from apps.lc.blocks import blocks_of
from apps.lc.models import LCApplication
from apps.mailbox.models import InboundEmail, OutboundEmail
from apps.masters.models import AppSetting, Supplier
from apps.plan.models import LCLine, PlanChange, PlanVersion
from apps.trades import steps
from apps.trades.models import SalesContract, Trade
from tests.helpers import client_for
from tests.line_helpers import add_line
from tests.plan_helpers import do, plan  # noqa: F401 - fixture used by name
from tests.test_step_5 import act, complete, done, world  # noqa: F401 - fixture used by name


def today() -> str:
    """Today as a request sends it."""
    # ISO text.
    return timezone.localdate().isoformat()


@pytest.fixture
def ready(world):
    """The LC pack of the first bank is prepared, and nobody else must check it."""
    # The check by a second person is off.
    AppSetting.objects.update_or_create(key="lc_pack_check", defaults={"value": "no"})
    # Submitted, which approves it.
    complete(world["users"][0], world["trade"], world["banks"][0])
    # World with its first application.
    return world | {"app": LCApplication.objects.get(line=world["lines"][0])}


def to_bank(world, kind: str = "giveToBank", **body):
    """Record that the first application was given or sent to the bank."""
    # The bank.
    bank = world["banks"][0]
    # The email finance saw.
    email = {"to": bank.rfq_email, "cc": "", "subject": "LC", "body": "Please find the application."}
    # Day or email.
    extra = {"email": email} if kind == "emailPack" else {"date": today()}
    # The Trade team gives the paper, finance sends the email.
    user = world["finance"] if kind == "emailPack" else world["users"][0]
    # The command.
    return act(user, world["trade"], {"type": kind, "bank": str(bank.pk)} | extra | body)


@pytest.mark.parametrize("kind", ["giveToBank", "emailPack"])
def test_both_ways_to_the_bank_wait_for_the_lc_date(ready, kind):
    """The email went out before the LC date, while the date by hand was refused (D32)."""
    # LC date in the future.
    LCLine.objects.filter(pk=ready["lines"][0].pk).update(lc_date=timezone.localdate() + timedelta(20))
    # Both ways.
    answer = to_bank(ready, kind)
    # The LC date is named and nothing was queued.
    assert answer.status_code in (409, 422) and "LC date" in answer.json()["detail"]
    # No email.
    assert not OutboundEmail.objects.filter(purpose="lc_pack").exists()


def test_no_application_by_email_after_the_quote_ended(ready):
    """An email could still go to the bank after the funding quote had ended (S4-F08)."""
    # Ended yesterday.
    FundingQuote.objects.update(valid_until=timezone.localdate() - timedelta(1))
    # Refused.
    assert to_bank(ready, "emailPack").status_code in (409, 422)


def test_another_supplier_of_the_trade_takes_the_go_ahead_back(ready):
    """After the supplier of the trade changed, approved documents with the old texts could go out (D32)."""
    # Another seller.
    other = Supplier.objects.create(name="Other Seller", documents_46a="Other", conditions_47a="Other")
    # Linked by the Trade team.
    done(ready["users"][1], ready["trade"], {"type": "linkSupplier", "supplier": str(other.pk)})
    # Go-ahead and documents are gone.
    ready["app"].refresh_from_db()
    # Both.
    assert not FundingQuote.objects.filter(go_ahead_at__isnull=False).exists()
    # A draft again.
    assert (ready["app"].status, ready["app"].generated_at) == ("draft", None)
    # Not for the bank.
    assert to_bank(ready).status_code == 409


def test_lc_in_another_currency_than_the_contract_is_blocked(world):
    """A line in another currency made an LC for the contract price in that currency (S5-F20)."""
    # Another currency.
    LCLine.objects.filter(pk=world["lines"][0].pk).update(currency="INR")
    # The application.
    app = LCApplication.objects.get(line=world["lines"][0])
    # Named.
    assert any("The currency of" in text for text in blocks_of(app))


def test_changed_terms_clear_what_was_typed(ready):
    """Declarations typed for the old amount stayed on the new application (S5-D08)."""
    # Another quantity.
    body = {"type": "changeLine", "line": str(ready["lines"][0].pk), "changes": {"qty": 400}}
    # Changed.
    client_for(ready["finance"]).post("/api/plan/actions", body, format="json")
    # Read again.
    ready["app"].refresh_from_db()
    # Typed values are gone, the expiry date stays.
    assert (ready["app"].overrides, ready["app"].fema_confirmed, ready["app"].insurance_value) == (
        {},
        False,
        None,
    )
    # Still there.
    assert ready["app"].expiry_date is not None


def test_giving_the_application_closes_open_questions(ready):
    """A question about a line at the bank could not be answered any more and stayed open for ever (D32)."""
    # A version with a question about the line.
    version = PlanVersion.objects.create(number=1, received_at=timezone.now(), status="inUse")
    # It is missing in the new file.
    change = PlanChange.objects.create(version=version, line=ready["lines"][0], question="missing")
    # Given.
    assert to_bank(ready).status_code == 200
    # Closed.
    change.refresh_from_db()
    # With a result.
    assert change.result


def test_lc_cannot_be_older_than_its_application(ready):
    """An LC date before the day the bank got the application was accepted (S5-A09)."""
    # Given today.
    to_bank(ready)
    # Issued years ago.
    body = {"type": "recordLc", "bank": str(ready["banks"][0].pk), "lcNo": "ABCD1", "issuedOn": "2020-01-01"}
    # Refused.
    assert act(ready["users"][0], ready["trade"], body).json()["code"] == "ISSUE_DATE_INVALID"


def test_step_4_opens_again_when_the_total_is_wrong(world):
    """Step 4 stayed done after a line lost half of its quantity (S4-W06)."""
    # Half of the first line.
    body = {"type": "changeLine", "line": str(world["lines"][0].pk), "changes": {"qty": 500}}
    # Changed.
    client_for(world["finance"]).post("/api/plan/actions", body, format="json")
    # Read again.
    world["trade"].refresh_from_db()
    # Open.
    assert steps.current_step(world["trade"]) == 4


def test_trade_with_lines_survives_the_unlink_of_its_contract(plan):
    """Taking the contract email off a trade removed the trade and left its LC lines without one (D33)."""
    # A trade that came from a contract only.
    trade = Trade.objects.create(stage="contract", supplier=plan["supplier"], quantity_mt=2000)
    # Its email.
    email = InboundEmail.objects.create(
        graph_message_id="c1",
        sender="x@seller.example",
        subject="contract",
        received_at=timezone.now(),
        kind="sales_contract",
        trade=trade,
        status="linked",
    )
    # Its reading.
    reading = Extraction.objects.create(email=email, kind="sales_contract", reader="r")
    # The contract.
    SalesContract.objects.create(trade=trade, extraction=reading, source="manual")
    # A line on it.
    line = add_line(trade, plan["banks"][0], 2000)
    # Unlinked.
    plan["trade_team"].patch(f"/api/mails/in-{email.pk}", {"trade": None}, format="json")
    # The line still has its trade.
    line.refresh_from_db()
    # Same trade.
    assert line.trade == trade


def test_screen_names_who_changed_a_line_last(plan):
    """The name shown was that of an earlier change (S4-D01)."""
    # A free line.
    line = add_line(None, plan["banks"][0], 100)
    # Trade, finance, Trade.
    for who, changes in (("trade_team", {"rate": 5}), ("finance", {"qty": 200}), ("trade_team", {"rate": 6})):
        # One change each.
        shown = do(plan[who], type="changeLine", line=str(line.pk), changes=changes).json()["lines"][0]
    # The last one.
    assert shown["changedBy"] == "trade"


def test_plan_actions_lock_before_they_read(plan):
    """Two people at the same moment saved over each other, also after the bank had the application (D32)."""
    # One line.
    line = add_line(plan["trade"], plan["banks"][0], 100)
    # One change with its queries.
    with CaptureQueriesContext(connection) as queries:
        # Changed.
        do(plan["finance"], type="changeLine", line=str(line.pk), changes={"qty": 200})
    # The queries in their order.
    texts = "\n".join(query["sql"] for query in queries)
    # The trades are locked before the line is read.
    assert 0 < texts.index('FROM "trades_trade"') < texts.index('SELECT "plan_lc_line"."id"')
