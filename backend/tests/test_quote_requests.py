"""Module: tests / emails around the funding quote: the request to finance and requests to banks.
Finance is asked once when a line is complete; a bank is asked only while the setting is on and after
finance has seen the email; the cost statement stays with finance. Every value is made up.
Scope: decisions D34, D35; default Q-S4-M01-1; DEV_CHANGES section 5
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from importlib import import_module

import pytest
from django.apps import apps as registry
from django.conf import settings as configured

from apps.core.errors import UpstreamFailed
from apps.extraction.routing import route
from apps.financing.models import BankAsk, FundingQuote, QuoteRequest
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.masters.models import AppSetting
from tests.line_helpers import add_line, add_quote, quote_email
from tests.plan_helpers import command, do, make_trade, plan  # noqa: F401 - fixture used by name
from tests.test_upload_kinds import post_upload

# Address of the finance team in these tests.
FINANCE = f"finance@{configured.COMPANY_MAIL_DOMAIN}"
# The two shared texts of a request to a bank.
SHARED = ("rfq_subject_template", "rfq_body_template")


def put(key: str, value: str) -> None:
    """Store one setting."""
    # Made or changed.
    AppSetting.objects.update_or_create(key=key, defaults={"value": value})


@pytest.fixture
def line(plan):
    """One complete line of 2,000 MT without a quote, with the address of finance known."""
    # Address.
    put("finance_email", FINANCE)
    # Finance gets its quotes itself; the tests about banks switch this on again.
    put("ask_banks", "no")
    # The line.
    return add_line(plan["trade"], plan["banks"][0], 2000)


def touch(plan, line, **changes) -> None:
    """Change a line on the plan screen."""
    # One action.
    assert do(plan["finance"], type="changeLine", line=str(line.pk), changes=changes).status_code == 200


def request_shown(plan) -> dict:
    """The request to finance as the trade screen shows it."""
    # One GET.
    return plan["finance"].get(f"/api/trades/{plan['trade'].pk}").json()["quoteRequest"]


def test_finance_is_asked_once_when_a_line_is_complete(plan, line):
    """The request goes by itself with the values of the line, once, and again after a change of terms
    (S4-W03, P-X20).
    """
    # A change that completes the line.
    touch(plan, line, qty=1990)
    # One email to finance.
    email = OutboundEmail.objects.get()
    # Address and contract.
    assert (email.to_addresses, email.status, "SC-T-1" in email.subject) == (FINANCE, "queued", True)
    # Bank, quantity, value and what to fill in.
    for text in (
        f"LC-{line.pk}",
        "Alpha Bank",
        "1,990 MT",
        "USD 2,336,260.00",
        "Confirmation (bank and rate):",
    ):
        # In the body.
        assert text in email.body_text, text
    # Nothing new happens.
    touch(plan, line, qty=1990)
    # Still one.
    assert OutboundEmail.objects.count() == 1
    # Other terms.
    touch(plan, line, qty=2000)
    # Asked again.
    assert QuoteRequest.objects.count() == 2


def test_answer_in_the_thread_needs_no_line_number(plan, line, monkeypatch):
    """A reply of finance in the email thread of the request finds its line (S4-A04)."""
    # Asked.
    touch(plan, line, qty=1990)
    # A mail client that names the conversation of what it sent.
    fake = type("Mail", (), {"send": lambda self, mail: "conv-1"})()
    # In place of the real one.
    monkeypatch.setattr(outbound, "mail_client", lambda: fake)
    # The send job.
    assert outbound.send_job(OutboundEmail.objects.get().pk) == "sent"
    # A reply with the rate only.
    reading = quote_email(FINANCE, "Re: quote", "Confirmation: Bank One, 0.5%", conversation_id="conv-1")
    # Read.
    route(reading)
    # On the line of the request.
    assert FundingQuote.objects.get().line == line


def test_without_an_address_the_screen_says_what_to_do(plan, line):
    """Nothing is sent without the address of finance; the trade screen says where to enter it."""
    # No address.
    put("finance_email", "")
    # Complete line.
    touch(plan, line, qty=1990)
    # Nothing sent, the reason shown.
    assert not OutboundEmail.objects.exists() and "company settings" in request_shown(plan)["problem"]
    # By hand the same.
    answer = command(plan["finance"], plan["trade"], type="sendQuoteRequest")
    # Refused.
    assert answer.json()["code"] == "FINANCE_EMAIL_MISSING"


def test_trade_team_asks_for_the_go_ahead(plan, line):
    """The Trade team can remind finance by email, only while a quote waits for the go-ahead."""
    # Nothing waits.
    assert command(plan["trade_team"], plan["trade"], type="askGoAhead").json()["code"] == "GO_AHEAD_EMPTY"
    # A quote.
    add_quote(line)
    # Asked.
    assert command(plan["trade_team"], plan["trade"], type="askGoAhead").status_code == 200
    # To finance, naming the line.
    email = OutboundEmail.objects.get()
    # Address and text.
    assert email.to_addresses == FINANCE and f"LC-{line.pk}" in email.body_text


def test_failed_email_says_why(plan, line, monkeypatch):
    """A request that could not be sent is marked failed, with a reason on the trade screen (S4-A03)."""

    def refuse_mail(*_parts):
        """A mailbox that cannot send, as the Graph adapter reports it."""
        # Typed error.
        raise UpstreamFailed(code="GRAPH_SEND_FAILED", message="The mailbox could not send the email.")

    # In place of the real one.
    monkeypatch.setattr(outbound, "mail_client", type("Mail", (), {"send": refuse_mail}))
    # Asked.
    touch(plan, line, qty=1990)
    # The send job.
    assert outbound.send_job(OutboundEmail.objects.get().pk) == "failed"
    # On the screen.
    shown = request_shown(plan)
    # Reason and no time.
    assert (shown["problem"], shown["sentAt"]) == ("The mailbox could not send the email.", None)


def ask_body(plan, line, bank=0, **email) -> dict:
    """The command that asks a bank, with the email finance saw."""
    # Bank of the test world.
    record = plan["banks"][bank]
    # The email.
    text = {"to": record.rfq_email, "cc": "", "subject": "Quote please", "body": "Please quote."} | email
    # The command.
    chosen = {"lines": [str(line.pk)], "bank": str(record.pk), "parts": ["conf"]}
    # With its type.
    return {"type": "askBank", "email": text} | chosen


@pytest.fixture
def asking(plan, line):
    """The setting is on and the texts are written."""
    # Switched on by an administrator.
    put("ask_banks", "yes")
    # Both texts.
    for key in SHARED:
        # Written by Emami.
        put(key, "Quote please")
    # World and line.
    return plan | {"line": line}


def test_no_bank_is_asked_while_the_setting_is_off(plan, line):
    """With the setting off finance gets its own quote: the server refuses to ask a bank (D35; S4-A03)."""
    # Switched off.
    answer = command(plan["finance"], plan["trade"], **ask_body(plan, line))
    # Refused and nothing queued.
    assert (answer.json()["code"], OutboundEmail.objects.exists()) == ("ASK_BANKS_OFF", False)


def test_only_finance_asks_a_bank_and_only_at_its_own_address(asking):
    """With the setting on, nobody else can ask, and the email goes to the bank of the master only
    (S4-A03, P-M14).
    """
    # Trade team.
    body = ask_body(asking, asking["line"])
    # Refused.
    assert command(asking["trade_team"], asking["trade"], **body).status_code == 403
    # Another address.
    wrong = ask_body(asking, asking["line"], to="someone@outside.example")
    # Refused.
    assert command(asking["finance"], asking["trade"], **wrong).json()["code"] == "ASK_TO_INVALID"
    # No part chosen.
    empty = body | {"parts": []}
    # Refused.
    assert command(asking["finance"], asking["trade"], **empty).json()["code"] == "ASK_PARTS"
    # Nothing was queued.
    assert not OutboundEmail.objects.exists() and not BankAsk.objects.exists()


@pytest.fixture
def replied(asking):
    """Both banks were asked and both answered."""
    # Both banks asked.
    for number in range(2):
        # One email each.
        body = ask_body(asking, asking["line"], number)
        # Accepted.
        assert command(asking["finance"], asking["trade"], **body).status_code == 200
    # Requests, first bank first.
    asks = list(BankAsk.objects.order_by("pk"))
    # Each replies with its own rate and last day.
    for ask, rate, day in zip(asks, ("0.60%", "0.50%"), ("30 Dec 2999", "29 Dec 2999"), strict=True):
        # In the wording of the request.
        text = f"Confirmation: our London desk, {rate}\nValid until: {day}"
        # From its own address.
        route(quote_email(ask.bank.rfq_email, f"Re: {ask.email.subject}", text))
    # World and requests.
    return asking | {"asks": asks}


def test_bank_replies_are_compared_and_chosen(replied):
    """Two banks answer their own request; finance takes the confirmation of the second one
    (S4-A05, S4-W05, S4-A04).
    """
    # Requests.
    asks = replied["asks"]
    # A reference in every subject (Q-S4-A04-1).
    assert [ask.email.subject for ask in asks] == [f"Quote please [ASK-{ask.pk}]" for ask in asks]
    # A reply alone makes no quote.
    assert not FundingQuote.objects.exists()
    # Chosen.
    body = {"type": "chooseReplies", "line": str(replied["line"].pk), "choices": {"conf": str(asks[1].pk)}}
    # Accepted.
    assert command(replied["finance"], replied["trade"], **body).status_code == 200
    # The quote.
    quote = FundingQuote.objects.get()
    # Bank, rate, last day; finance must still release it.
    assert (quote.parts["conf"]["bank"], quote.parts["conf"]["rate"], str(quote.valid_until)) == (
        str(asks[1].bank),
        "0.50%",
        "2999-12-29",
    )
    # No go-ahead.
    assert quote.go_ahead_at is None


def test_reply_from_another_domain_is_not_a_bank_reply(asking):
    """The reference alone is not enough: the sender must be of the bank's domain."""
    # Asked.
    command(asking["finance"], asking["trade"], **ask_body(asking, asking["line"]))
    # From outside, with the right reference.
    route(quote_email("x@outside.example", f"Re: [ASK-{BankAsk.objects.get().pk}]", "Confirmation: X, 9%"))
    # Not stored.
    assert BankAsk.objects.get().reply == {} and not FundingQuote.objects.exists()


def test_a_request_needs_its_text(plan, line):
    """A new installation has a first wording for banks; without any text a request is refused
    (D35; S4-M01).
    """
    # Texts by key.
    texts = dict(AppSetting.objects.filter(key__in=SHARED).values_list("key", "value"))
    # Both are written, with a place for the lines.
    assert texts[SHARED[0]] and "{lines}" in texts[SHARED[1]]
    # An administrator removed them.
    AppSetting.objects.filter(key__in=SHARED).update(value="")
    # Switched on.
    put("ask_banks", "yes")
    # Asked.
    answer = command(plan["finance"], plan["trade"], **ask_body(plan, line))
    # Names what is missing.
    assert answer.status_code == 409 and "the RFQ text" in answer.json()["detail"]


def test_migration_keeps_an_edited_text(db):
    """The clearing step empties only the seeded wording; a text an administrator saved stays."""
    # The migration and the seeded texts.
    step = import_module("apps.masters.migrations.0011_empty_rfq_wording_auto")
    # Seeded texts by key.
    seeded = {key: value for key, value, _note in step.SEEDED}
    # Subject edited, body still as seeded.
    put(SHARED[0], "Our own subject")
    # Seeded body back.
    put(SHARED[1], seeded[SHARED[1]])
    # Run the step.
    step.clear_seeded(registry, None)
    # Stored texts.
    stored = dict(AppSetting.objects.filter(key__in=SHARED).values_list("key", "value"))
    # Edited text kept, seeded text gone.
    assert (stored[SHARED[0]], stored[SHARED[1]]) == ("Our own subject", "")


def test_a_bank_can_have_its_own_text(plan):
    """An administrator saves a text for one bank; that bank uses it and the others the shared one."""
    # A shared text for every other bank.
    for key in SHARED:
        # Written by Emami.
        put(key, "Quote please")
    # Administrator of the masters, and two banks.
    admin, (own, other) = plan["finance"], plan["banks"]
    # Text for one bank.
    text = {"subject": "Quote for {contract_ref}", "body": "Dear team, please quote."}
    # Saved.
    saved = admin.put(f"/api/templates/rfq_bank_{own.pk}", text, format="json")
    # Named after its bank.
    assert (saved.status_code, saved.json()["name"]) == (200, "RFQ to Alpha Bank")
    # Template in use per bank, as the screens read it.
    used = {row["id"]: row["rfqTemplateId"] for row in admin.get("/api/masters").json()["banks"]}
    # Own and shared.
    assert (used[str(own.pk)], used[str(other.pk)]) == (f"rfq_bank_{own.pk}", "rfq")
    # No template for a bank that does not exist.
    assert admin.put("/api/templates/rfq_bank_999999", {}, format="json").status_code == 404


@pytest.fixture
def statement(plan, line):
    """A quote and a stored cost statement, with the command that attaches it."""
    # The quote.
    add_quote(line)
    # The file: kept, never read.
    stored = post_upload(plan["finance"], "cost_statement", "Statement", plan["trade"])
    # Stored.
    assert stored.status_code == 201, stored.json()
    # The command.
    return {"type": "setCostStatement", "line": str(line.pk), "fileId": stored.json()["fileId"]}


def test_cost_statement_is_for_finance_only(plan, statement):
    """Attached to the quote, finance opens it; the Trade team neither sees nor opens nor uploads one
    (S4-D04).
    """
    # Attached.
    assert command(plan["finance"], plan["trade"], **statement).status_code == 200
    # The quote as each sees it.
    shown = [
        plan[who].get("/api/plan").json()["lines"][0]["quote"]["costStatement"]
        for who in ("finance", "trade_team")
    ]
    # Finance only.
    assert shown == [statement["fileId"], None]
    # The file itself.
    url = f"/api/files/{statement['fileId']}"
    # Served and refused.
    assert (plan["finance"].get(url).status_code, plan["trade_team"].get(url).status_code) == (200, 404)
    # No upload by the Trade team.
    assert post_upload(plan["trade_team"], "cost_statement", "X", plan["trade"]).status_code == 403
    # Taken off again.
    command(plan["finance"], plan["trade"], **statement | {"fileId": None})
    # Gone.
    assert FundingQuote.objects.get().cost_statement is None


def test_cost_statement_must_belong_to_the_trade(plan, statement):
    """A policy copy, a file of another trade and a bad id are all refused as not found."""
    # A policy copy of the same trade: other roles can open it.
    policy = post_upload(plan["desk"], "insurance_policy", "Policy", plan["trade"]).json()["fileId"]
    # Another trade.
    other = make_trade(plan["supplier"], "SC-9")
    # Its statement.
    foreign = post_upload(plan["finance"], "cost_statement", "S2", other).json()["fileId"]
    # Each id.
    for file_id in (policy, foreign, "att-999999", "x"):
        # Refused.
        answer = command(plan["finance"], plan["trade"], **statement | {"fileId": file_id})
        # Not found.
        assert answer.status_code == 404
