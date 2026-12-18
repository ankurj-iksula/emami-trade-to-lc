"""Module: tests / the funding quote of an LC line and the go-ahead of finance.
A quote has up to three parts, each possibly from another bank; it is read from finance's email or typed;
the LC goes on only after the go-ahead. Every value is made up.
Scope: decisions D34, D35; DEV_CHANGES section 5
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from datetime import timedelta

import pytest
from django.conf import settings as configured
from django.utils import timezone

from apps.core.models import AuditEntry
from apps.extraction.routing import route
from apps.financing.models import FundingQuote
from apps.financing.parts import percent_of
from apps.financing.quote_text import read_blocks
from tests.line_helpers import add_line, add_quote, quote_email
from tests.plan_helpers import command, do, make_trade, plan  # noqa: F401 - fixture used by name

# A quote as finance could write it.
TEXT = "\n".join(
    [
        "Dear team, the final quote:",
        "LC line: LC-{line}",
        "Confirmation (bank and rate): Bank One London, 0.45% p.a.",
        "Interim funding (bank and rate): Bank Two, SOFR + 0.90%",
        "RA funding (bank and rate): Bank Three, SOFR + 1.10%",
        "Valid until: 31 Dec 2999",
        "Funding code: FC-9",
        "",
    ]
)


@pytest.fixture
def line(plan):
    """One line of 2,000 MT without a quote."""
    # The whole contract at the first bank.
    return add_line(plan["trade"], plan["banks"][0], 2000)


def ours() -> str:
    """An address of the company that is no user with the go-ahead right."""
    # In the company's domain.
    return f"finance@{configured.COMPANY_MAIL_DOMAIN}"


def typed(plan, line, **changes):
    """Finance types a quote with one part."""
    # One good part.
    part = {"bank": "Bank One", "rate": "0.45% p.a."}
    # The command.
    body = {"type": "saveQuote", "line": str(line.pk), "parts": {"conf": part}, "validUntil": "2999-12-31"}
    # With changes.
    return command(plan["finance"], plan["trade"], **body | changes)


def release(client, plan, line):
    """Give the go-ahead for one line."""
    # One command.
    return command(client, plan["trade"], type="giveGoAhead", lines=[str(line.pk)])


def test_email_of_a_colleague_fills_the_three_parts(plan, line):
    """Each part keeps its own bank and rate; a colleague without the right releases nothing
    (S4-W04, S4-A04, S4-D03, S4-D05, S4-F03, S4-F06, S4-F07).
    """
    # The email arrives.
    route(quote_email(ours(), "Final quote", TEXT.format(line=line.pk)))
    # The line on the screen.
    shown = plan["finance"].get("/api/plan").json()["lines"][0]
    # Its quote.
    quote = shown["quote"]
    # Bank and rate of each part.
    assert [(quote[key]["bank"], quote[key]["rate"]) for key in ("conf", "interim", "ra")] == [
        ("Bank One London", "0.45% p.a."),
        ("Bank Two", "SOFR + 0.90%"),
        ("Bank Three", "SOFR + 1.10%"),
    ]
    # Code, last day, source; waits for the go-ahead.
    assert [quote[key] for key in ("fundingCode", "validUntil", "source", "goAhead")] == [
        "FC-9",
        "2999-12-31",
        "email",
        None,
    ]
    # State of the line.
    assert shown["state"] == "goAhead"


def test_one_email_can_quote_several_lines(plan, line):
    """Two blocks in one email go to their own lines, also on two trades (S4-D02)."""
    # A line of another trade.
    other = add_line(make_trade(plan["supplier"], "SC-T-2"), plan["banks"][1], 2000)
    # One email for both.
    text = TEXT.format(line=line.pk) + "\n" + TEXT.format(line=other.pk).replace("FC-9", "FC-10")
    # Arrives.
    route(quote_email(ours(), "Quotes", text))
    # One each.
    assert list(FundingQuote.objects.order_by("line").values_list("line", "funding_code")) == [
        (line.pk, "FC-9"),
        (other.pk, "FC-10"),
    ]


def test_quoted_older_text_does_not_win():
    """In a reply the newest block of a line comes first; the older one below it is left out (S4-A04)."""
    # New rate above the quoted email.
    text = TEXT.format(line=5).replace("0.45%", "0.40%") + "\n".join(
        f"> {part}" for part in TEXT.format(line=5).splitlines()
    )
    # One block.
    blocks = read_blocks(text)
    # The newer rate.
    assert (len(blocks), blocks[0].parts["conf"]["rate"]) == (1, "0.40% p.a.")


@pytest.mark.parametrize("sender", ["desk@bank.example", "finance@company.example"])
def test_quote_from_outside_is_not_used(plan, line, sender):
    """Only the company's own domain, or a user who links the email, can bring a quote (S4-D02)."""
    # From outside.
    reading = quote_email(sender, "Final quote", TEXT.format(line=line.pk))
    # Read.
    route(reading)
    # Not stored, and recorded.
    assert not FundingQuote.objects.exists()
    # In the audit log.
    assert AuditEntry.objects.filter(action="QUOTE_UNLINKED").count() == 1
    # A user of finance links it to the trade.
    url = f"/api/mails/in-{reading.email_id}"
    # Accepted.
    assert plan["finance"].patch(url, {"trade": str(plan["trade"].pk)}, format="json").status_code == 200
    # Now used.
    assert FundingQuote.objects.get().line == line


def test_quote_without_a_reference_is_not_guessed(plan, line):
    """A quote that names no line and answers no request stays unmatched, even when one line is open
    (S4-D02).
    """
    # Another line is at the bank already.
    add_line(plan["trade"], plan["banks"][1], 10, given_on=timezone.localdate())
    # Only a rate.
    route(quote_email(ours(), "Rates", "Confirmation: Bank One, 0.5%"))
    # Nobody knows which line it is for.
    assert not FundingQuote.objects.exists()
    # Opening bank and quantity together are enough.
    route(quote_email(ours(), "Rates 2", "LC bank: Alpha Bank\nQuantity: 2,000 MT\nConfirmation: B, 0.5%"))
    # On its line.
    assert FundingQuote.objects.get().line == line


def test_unclear_part_must_be_checked_first(plan, line):
    """A part without its bank has a low confidence; the go-ahead waits until finance has looked at it
    (S4-W04, S4-A04, S4-M02).
    """
    # No bank for the confirmation.
    route(quote_email(ours(), "Quote", TEXT.format(line=line.pk).replace("Bank One London, ", "")))
    # Refused with the name of the part.
    answer = release(plan["finance"], plan, line)
    # Plain words.
    assert answer.status_code == 409 and "Check the values of: confirmation." in answer.json()["detail"]
    # Finance types the bank.
    parts = FundingQuote.objects.get().parts
    # Completed.
    parts["conf"]["bank"] = "Bank One"
    # Saved.
    assert typed(plan, line, parts=parts).status_code == 200
    # Released.
    assert release(plan["finance"], plan, line).status_code == 200


@pytest.mark.parametrize(
    ("last", "words"),
    [
        ("2020-01-01", "ended on 2020-01-01"),
        (None, "before the LC date"),
    ],
)
def test_go_ahead_needs_a_quote_that_covers_the_lc_date(plan, line, last, words):
    """A quote that ended or ends before the LC date cannot be released (S4-F08, S4-W06)."""
    # LC date tomorrow.
    line.lc_date = timezone.localdate() + timedelta(1)
    # Saved.
    line.save()
    # The quote; None stands for a quote that ends today.
    typed(plan, line, validUntil=timezone.localdate().isoformat() if last is None else last)
    # Refused.
    answer = release(plan["finance"], plan, line)
    # Plain words.
    assert answer.status_code == 409 and words in answer.json()["detail"]


def test_go_ahead_needs_every_value_of_the_line(plan):
    """A line without a bank cannot be released, and the message names what is missing (S4-W06)."""
    # No bank yet.
    line = add_line(plan["trade"], None, 2000)
    # Refused.
    answer = release(plan["finance"], plan, line)
    # Named.
    assert "Missing: LC bank." in answer.json()["detail"]


def test_only_finance_gives_the_go_ahead(plan, line):
    """The Trade team, Import-Export and Audit cannot release a line (S4-A06, S4-M03, P-M16)."""
    # A quote.
    typed(plan, line)
    # Each other role.
    for client in (plan["trade_team"], plan["desk"], plan["audit"]):
        # Refused.
        assert release(client, plan, line).status_code == 403
    # Nothing released.
    assert FundingQuote.objects.get().go_ahead_at is None


def test_released_quote_is_closed_until_finance_takes_it_back(plan, line):
    """After the go-ahead the quote cannot be changed; finance can take the go-ahead back."""
    # Typed and released.
    typed(plan, line)
    # Go-ahead.
    release(plan["finance"], plan, line)
    # A change is refused.
    assert typed(plan, line).json()["code"] == "GO_AHEAD_GIVEN"
    # Taken back.
    body = {"type": "takeBackGoAhead", "line": str(line.pk)}
    # Accepted.
    assert command(plan["finance"], plan["trade"], **body).status_code == 200
    # Nothing left to take back.
    assert command(plan["finance"], plan["trade"], **body).json()["code"] == "GO_AHEAD_NONE"
    # Open again.
    assert typed(plan, line, fundingCode="FC-2").status_code == 200


def test_step_4_is_approved_when_every_line_is_released(plan, line):
    """Step 4 waits for the go-ahead of each line and completes with it; CAD lines need none
    (S4-W02, S4-F09, S4-A07).
    """
    # Smaller line and a CAD line for the rest.
    do(plan["finance"], type="changeLine", line=str(line.pk), changes={"qty": 1500})
    # Cash against documents.
    add_line(plan["trade"], None, 500, payment_kind="cad")
    # Not ready.
    answer = command(plan["finance"], plan["trade"], type="approveStep", step=4)
    # The line is named.
    assert answer.status_code == 409 and f"LC-{line.pk}" in answer.json()["detail"]
    # Quote and go-ahead.
    typed(plan, line)
    # Released.
    release(plan["finance"], plan, line)
    # Approved.
    assert command(plan["finance"], plan["trade"], type="approveStep", step=4).status_code == 200


def test_later_quote_does_not_replace_a_released_one(plan, line):
    """A quote that arrives after the go-ahead is kept as newer mail and changes nothing (S4-A04)."""
    # Released.
    quote = add_quote(line, plan["boss"])
    # Another quote arrives.
    reading = quote_email(ours(), "New quote", TEXT.format(line=line.pk))
    # Read.
    route(reading)
    # As stored.
    quote.refresh_from_db()
    # Old values, newer email noted.
    assert (quote.funding_code, quote.newer_email) == ("FC1", reading.email)


def test_rates_are_for_finance_only(plan, line):
    """The Trade team sees which banks and that a quote is there, never a rate or a code
    (Q-S6-A06-1; S4-W07).
    """
    # A quote with a secret code.
    typed(plan, line, fundingCode="SECRET-1")
    # Changed once, so that the history has an old and a new value.
    typed(plan, line, fundingCode="SECRET-1", parts={"conf": {"bank": "Bank One", "rate": "0.77%"}})
    # Every screen of the line.
    for url in ("/api/plan", f"/api/plan/lines/{line.pk}", f"/api/trades/{plan['trade'].pk}"):
        # Trade and finance.
        hidden, shown = (str(plan[who].get(url).json()) for who in ("trade_team", "finance"))
        # Nothing secret for the Trade team.
        assert not any(word in hidden for word in ("0.77", "0.45%", "SECRET-1")), url
        # Finance sees it.
        assert "0.77" in shown


def test_quote_email_is_hidden_from_the_trade_team(plan, line):
    """The mailbox shows a quote email to finance only."""
    # Arrives and is stored on the line.
    route(quote_email(ours(), "Final quote", TEXT.format(line=line.pk)))
    # Types in each mailbox.
    types = [
        [mail["type"] for mail in plan[who].get("/api/mails").json()] for who in ("finance", "trade_team")
    ]
    # Finance only.
    assert types == [["quote"], []]


@pytest.mark.parametrize(("corrected", "left"), [(False, []), (True, ["hand"])])
def test_email_taken_off_its_trade_takes_the_quote_along(plan, line, corrected, left):
    """Unlinking the email removes a quote nobody worked on; a corrected one stays as typed (S4-A04)."""
    # Arrives.
    reading = quote_email(ours(), "Final quote", TEXT.format(line=line.pk))
    # Stored.
    route(reading)
    # Corrected by finance in the second case.
    if corrected:
        # Another part.
        typed(plan, line)
    # Unlinked.
    answer = plan["finance"].patch(f"/api/mails/in-{reading.email_id}", {"trade": None}, format="json")
    # Accepted.
    assert answer.status_code == 200
    # Gone, or kept as typed by hand.
    assert list(FundingQuote.objects.values_list("source", flat=True)) == left


@pytest.mark.parametrize(
    ("parts", "words"),
    [
        ({}, "at least one part"),
        ({"conf": {"bank": "Bank One", "rate": ""}}, "both the bank and the rate"),
        ("x", "at least one part"),
    ],
)
def test_incomplete_quote_is_refused(plan, line, parts, words):
    """Bank and rate go together, and a quote needs one part."""
    # Typed.
    answer = typed(plan, line, parts=parts)
    # Plain message.
    assert answer.status_code == 422 and words in answer.json()["detail"]


@pytest.mark.parametrize(
    ("text", "percent"),
    [
        ("0.45% p.a.", 0.45),
        ("45 bps", 0.45),
        ("SOFR + 90 basis points", 0.9),
        ("NIL", None),
        ("USD 250", None),
    ],
)
def test_percent_of_a_rate_text(text, percent):
    """Basis points become percent per year; a text without a percent has none
    (Q-S4-F04-1; S4-F04, S4-D04).
    """
    # Read value.
    found = percent_of(text)
    # As a number.
    assert (float(found) if found is not None else None) == percent
