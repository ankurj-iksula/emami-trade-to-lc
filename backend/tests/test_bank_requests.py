"""Module: tests / one request to a bank for several LC lines, and its reply.
The system asks the banks by default, after finance has seen the email; a reply is never the go-ahead.
Scope: decisions D35, D41, D43; DEV_CHANGES section 0
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

import pytest
from django.utils import timezone

from apps.extraction.jobs import process_email
from apps.extraction.routing import route
from apps.financing import incoming, request
from apps.financing.models import BankAsk, FundingQuote
from apps.mailbox.models import DocumentKind, InboundEmail, OutboundEmail
from apps.masters.models import AppSetting
from tests.line_helpers import add_line, quote_email
from tests.mis_helpers import column_of, table_of
from tests.plan_helpers import command, do, plan  # noqa: F401 - fixture used by name


@pytest.fixture
def lines(plan):
    """Two complete lines of 1,000 MT on one trade, one at each LC bank."""
    # Both lines.
    return [add_line(plan["trade"], bank, 1000) for bank in plan["banks"]]


def ask(plan, lines, **changes):
    """Ask the first bank for the confirmation of some lines."""
    # The bank.
    bank = plan["banks"][0]
    # The email finance saw.
    email = {"to": bank.rfq_email, "cc": "", "subject": "Quote please", "body": "Two LCs."} | changes
    # The command.
    body = {"lines": [str(line.pk) for line in lines], "bank": str(bank.pk), "parts": ["conf"]}
    # Sent.
    return command(plan["finance"], plan["trade"], type="askBank", email=email, **body)


def shown(plan, who: str = "finance") -> dict:
    """The trade screen of a role."""
    # One GET.
    return plan[who].get(f"/api/trades/{plan['trade'].pk}").json()


def test_screen_offers_the_request_for_each_bank(plan, lines):
    """A new installation asks the banks: the screen has the email of each bank and the text of each line
    (D35; S4-A03).
    """
    # The trade screen.
    asks = shown(plan)["bankAsks"]
    # On, with a text for each line.
    assert asks["on"] and set(asks["texts"]) == {str(line.pk) for line in lines}
    # Labels a bank can answer to.
    assert "LC opening bank: Alpha Bank" in asks["texts"][str(lines[0].pk)]
    # The lines stay to be filled by the screen, the contract is in the subject.
    assert "{lines}" in asks["banks"][0]["body"] and "SC-T-1" in asks["banks"][0]["subject"]
    # Its address, and no second way through finance.
    assert asks["banks"][0]["to"] == plan["banks"][0].rfq_email and shown(plan)["quoteRequest"] is None
    # Nothing for the Trade team.
    assert shown(plan, "trade_team")["bankAsks"] == {"on": False, "texts": {}, "banks": [], "asks": []}


def test_nothing_goes_out_by_itself(plan, lines):
    """Neither finance nor a bank gets an email when a line is complete (D35)."""
    # The address of finance is known.
    AppSetting.objects.update_or_create(key="finance_email", defaults={"value": "finance@emami.example"})
    # A change of a complete line.
    do(plan["finance"], type="changeLine", line=str(lines[0].pk), changes={"qty": 990})
    # No email.
    assert not OutboundEmail.objects.exists()
    # The other way is closed.
    assert command(plan["finance"], plan["trade"], type="sendQuoteRequest").json()["code"] == "ASK_BANKS_ON"


def test_one_email_for_two_lines_and_one_reply_for_both(plan, lines):
    """Two lines share one email; the rates of the reply go to both, and nothing is released (D43, D41)."""
    # Asked.
    assert ask(plan, lines).status_code == 200
    # One email, two requests.
    asks = list(BankAsk.objects.order_by("pk"))
    # The reference of the first one.
    assert OutboundEmail.objects.get().subject == f"Quote please [ASK-{asks[0].pk}]" and len(asks) == 2
    # The bank answers once.
    sender = plan["banks"][0].rfq_email
    # Its reply.
    route(quote_email(sender, f"Re: Quote please [ASK-{asks[0].pk}]", "Confirmation: 0.50% p.a. Min USD 350"))
    # On both lines.
    replies = [item["reply"]["conf"] for item in shown(plan)["bankAsks"]["asks"]]
    # The same rate.
    assert replies == ["0.50% p.a. Min USD 350"] * 2
    # A bank never gives the go-ahead.
    assert not FundingQuote.objects.exists()


def test_reply_with_two_rates_goes_line_by_line(plan, lines):
    """A reply that names the lines gives each its own rate (D43)."""
    # Asked.
    ask(plan, lines)
    # The first request.
    first = BankAsk.objects.order_by("pk").first()
    # Two blocks.
    text = "\n".join(
        f"LC line: LC-{line.pk}\nConfirmation: {rate}"
        for line, rate in zip(lines, ("0.40%", "0.60%"), strict=True)
    )
    # Arrives.
    route(quote_email(plan["banks"][0].rfq_email, f"Re: [ASK-{first.pk}]", text))
    # Each its own.
    assert list(BankAsk.objects.order_by("line").values_list("reply__conf", flat=True)) == ["0.40%", "0.60%"]


@pytest.mark.parametrize("changes", [{"body": "Please quote: {lines}"}, {"subject": "Quote for {parts}"}])
def test_an_unfilled_text_is_not_sent(plan, lines, changes):
    """A field name that nobody filled never reaches a bank."""
    # With a field left.
    answer = ask(plan, lines, **changes)
    # Refused, nothing queued.
    assert (answer.json()["code"], OutboundEmail.objects.exists()) == ("ASK_TEXT_INVALID", False)


def test_chosen_reply_survives_the_unlink_of_an_older_email(plan, lines):
    """A quote made from bank replies was deleted with an earlier email of the same line (S4-A04)."""
    # An email of a colleague first.
    reading = quote_email(
        plan["boss"].email.replace("boss", "desk"), "Q", f"LC line: LC-{lines[0].pk}\nConfirmation: B, 1%"
    )
    # Stored.
    route(reading)
    # A bank reply.
    made = BankAsk.objects.create(
        line=lines[0], bank=plan["banks"][1], parts=["conf"], reply={"conf": "0.3%"}
    )
    # Chosen.
    body = {"type": "chooseReplies", "line": str(lines[0].pk), "choices": {"conf": str(made.pk)}}
    # Accepted.
    assert command(plan["finance"], plan["trade"], **body).status_code == 200
    # The old email is taken off.
    incoming.detach(reading, None)
    # The chosen quote is still there.
    assert FundingQuote.objects.get().parts["conf"]["rate"] == "0.3%"


def test_a_line_is_claimed_once(plan, lines):
    """Two jobs at the same moment sent finance the same request twice (S4-W03)."""
    # Both jobs read the lines before either marked them.
    first, second = request.claim(list(lines)), request.claim(list(lines))
    # Only the first one sends.
    assert (len(first), len(second)) == (2, 0)


def test_bank_request_closes_with_other_terms(plan, lines):
    """A late reply to a request with the old amount is not used (D32)."""
    # Asked.
    ask(plan, lines[:1])
    # Another quantity.
    do(plan["finance"], type="changeLine", line=str(lines[0].pk), changes={"qty": 900})
    # Closed.
    assert BankAsk.objects.get().closed


def test_reply_for_one_line_leaves_the_other_alone(plan, lines):
    """A reply that names one line of two is not used for the other one, now or later (D43)."""
    # Asked for both.
    ask(plan, lines)
    # The first request.
    first, sender = BankAsk.objects.order_by("pk").first(), plan["banks"][0].rfq_email
    # Subject of every reply.
    subject = f"Re: [ASK-{first.pk}]"
    # The second line only.
    route(quote_email(sender, subject, f"LC line: LC-{lines[1].pk}\nConfirmation: 0.60%"))
    # The first one still waits.
    waiting, answered = BankAsk.objects.order_by("line")
    # No rate and no reply.
    assert (waiting.reply, waiting.reply_at, answered.reply) == ({}, None, {"conf": "0.60%"})
    # Then the first line.
    route(quote_email(sender, f"RE: {subject}", f"LC line: LC-{lines[0].pk}\nConfirmation: 0.40%"))
    # Both have their own.
    assert list(BankAsk.objects.order_by("line").values_list("reply__conf", flat=True)) == ["0.40%", "0.60%"]


def test_request_has_no_empty_rows(plan, lines):
    """A value that is not known is left out of the email to a bank (D43)."""
    # Text of each line.
    texts = shown(plan)["bankAsks"]["texts"].values()
    # Every row has a value.
    assert texts and all(row.split(": ", 1)[1].strip(" -") for text in texts for row in text.splitlines())


def test_plan_export_has_the_lines_on_screen(plan, lines):
    """POST /exports/plan gives the lines of the status, bank and search of the screen (S6-A06)."""
    # All lines.
    names = column_of(table_of(plan["finance"], "/api/exports/plan", {}), "LC line")
    # Both.
    assert {str(line) for line in lines} <= set(names)
    # One bank, waiting for a quote.
    filters = {"group": "quote", "bank": str(plan["banks"][0].pk), "q": str(lines[0]).lower()}
    # One line.
    table = table_of(plan["finance"], "/api/exports/plan", filters)
    # With the words of the screen.
    assert column_of(table, "LC line") == [str(lines[0])]
    # Its status.
    assert column_of(table, "Status") == ["Waiting for finance quote"]
    # Nothing is given to the bank.
    assert table_of(plan["finance"], "/api/exports/plan", {"group": "given"})[1] == []
    # Another filter is refused.
    wrong = plan["finance"].post("/api/exports/plan", {"filters": {"group": "other"}}, format="json")
    # Plain refusal.
    assert wrong.status_code == 422


def received(sender: str, subject: str, text: str) -> InboundEmail:
    """An email as the mailbox stores it, after the job has read it."""
    # Stored.
    email = InboundEmail.objects.create(
        graph_message_id=subject, sender=sender, subject=subject, body_text=text, received_at=timezone.now()
    )
    # The job.
    process_email(email.pk)
    # Read again.
    email.refresh_from_db()
    # With its kind.
    return email


def test_quotes_are_recognised_without_the_ai(plan, lines):
    """The answer of a bank and the final email of finance are quotes by rule, also without the AI (D41)."""
    # Asked.
    ask(plan, lines[:1])
    # The request.
    number, bank = BankAsk.objects.get().pk, plan["banks"][0].rfq_email
    # No word the key word reader knows.
    reply = received(bank, f"Re: Quote please [ASK-{number}]", "Confirmation: 0.50% p.a.")
    # Stored with the request.
    assert (reply.kind, BankAsk.objects.get().reply) == (DocumentKind.BANK_QUOTE, {"conf": "0.50% p.a."})
    # The final email.
    text = f"LC line: LC-{lines[0].pk}\nConfirmation: Bank Beta, 0.45% p.a."
    # From a user with the right.
    assert received(plan["boss"].email, "Final", text).kind == DocumentKind.BANK_QUOTE
    # It is the go-ahead.
    assert FundingQuote.objects.get().go_ahead_by_email
    # An outsider's email with the same text is left to the AI.
    assert received("desk@outside.example", "Offer", text).kind == DocumentKind.OTHER
    # And so is a colleague's email without rates.
    assert received(plan["boss"].email, "Lunch", "Confirmation: see you at 1 pm").kind == DocumentKind.OTHER
