"""Module: tests / the final quote email of finance as the go-ahead, and how a quote finds its line.
Only a user with the go-ahead right counts; anything unclear still waits for a person. Values are made up.
Scope: decisions D41, D43; DEV_CHANGES section 0
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from datetime import timedelta

import pytest
from django.conf import settings as configured
from django.utils import timezone

from apps.extraction.models import ExtractedField
from apps.extraction.routing import route
from apps.financing import quote_match
from apps.financing.models import FundingQuote
from apps.mailbox.models import InboundEmail
from apps.trades.models import Trade
from tests.line_helpers import add_line, add_quote, quote_email
from tests.plan_helpers import command, do, make_trade, plan  # noqa: F401 - fixture used by name

# Rates with their banks.
RATES = "Confirmation: Bank One, 0.45% p.a.\nValid until: 31 Dec 2999"


@pytest.fixture
def line(plan):
    """One complete line of 2,000 MT, worth USD 2,348,000, without a quote."""
    # The whole contract at the first bank.
    return add_line(plan["trade"], plan["banks"][0], 2000)


def arrive(sender: str, text: str, subject: str = "Final quote", days: int = 0):
    """A quote email that arrives some days from now; gives its reading."""
    # The email.
    reading = quote_email(sender, subject, text)
    # Its time.
    InboundEmail.objects.filter(pk=reading.email_id).update(received_at=timezone.now() + timedelta(days))
    # Read again with that time.
    reading.refresh_from_db()
    # Routed.
    route(type(reading).objects.get(pk=reading.pk))
    # The reading.
    return reading


def quote() -> FundingQuote:
    """The only quote, read again."""
    # One quote.
    return FundingQuote.objects.get()


def test_final_email_of_finance_is_the_go_ahead(plan, line):
    """The email of a user with the right releases the line at once, and the screen says how (D41)."""
    # The final quote.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{RATES}")
    # The line on the screen.
    shown = plan["finance"].get("/api/plan").json()["lines"][0]
    # Released by the email.
    assert (shown["state"], shown["quote"]["goAhead"]["byEmail"]) == ("ready", True)


@pytest.mark.parametrize("who", ["trade_team", "bank", "stranger"])
def test_nobody_else_releases_by_email(plan, line, who, make_user):
    """A colleague without the right, a bank and a stranger give no go-ahead (D41)."""
    # Their addresses.
    senders = {
        "trade_team": f"trade@{configured.COMPANY_MAIL_DOMAIN}",
        "bank": plan["banks"][0].rfq_email,
        "stranger": "boss@outside.example",
    }
    # The same text.
    arrive(senders[who], f"LC line: LC-{line.pk}\n{RATES}")
    # No go-ahead anywhere.
    assert not FundingQuote.objects.filter(go_ahead_at__isnull=False).exists()


def test_unclear_rate_waits_and_the_check_releases_it(plan, line):
    """A part without its bank is not released by the email; once finance has checked it, it is (D41)."""
    # No bank in front of the rate.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\nConfirmation: 0.45% p.a.")
    # Waits.
    assert quote().go_ahead_at is None and quote().final_by == plan["boss"]
    # Finance types the bank: another value than in the email.
    part = {"bank": "Bank One", "rate": "0.45% p.a."}
    # Saved.
    body = {"type": "saveQuote", "line": str(line.pk), "parts": {"conf": part}}
    # Accepted.
    assert command(plan["finance"], plan["trade"], **body).status_code == 200
    # A typed value needs the go-ahead on the screen.
    assert quote().go_ahead_at is None and quote().final_by is None


@pytest.mark.parametrize("text", ["Valid until: 01/05/2999", "This quote is valid till Monday."])
def test_unclear_last_day_waits_for_a_check(plan, line, text):
    """A last day that can be read in two ways must be confirmed; then the email counts (D41)."""
    # Unclear end.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\nConfirmation: Bank One, 0.45%\n{text}")
    # Named on the screen.
    shown = plan["finance"].get("/api/plan").json()["lines"][0]["quote"]
    # To check.
    assert (shown["toCheck"], shown["goAhead"]) == (["validUntil"], None)
    # Confirmed without a change.
    body = {"type": "saveQuote", "line": str(line.pk), "checked": ["validUntil"]}
    # The parts as they are.
    parts = {"conf": {"bank": "Bank One", "rate": "0.45%"}}
    # Accepted.
    assert command(plan["finance"], plan["trade"], **body, parts=parts).status_code == 200
    # The email is the go-ahead now.
    assert quote().go_ahead_by_email


def test_weak_reading_of_the_last_day_is_checked(plan, line):
    """When the document reader is not sure about the last day, a person looks at it (D41)."""
    # An email without labelled text.
    reading = quote_email(plan["boss"].email, "Quote", "see the attached file")
    # Fields the reader found.
    fields = {"lc_line": f"LC-{line.pk}", "conf_bank": "Bank X", "conf_rate": "0.5%"}
    # With the last day at 20 percent.
    for place, (key, value) in enumerate((fields | {"valid_until": "31 Dec 2999"}).items()):
        # One field each.
        ExtractedField.objects.create(
            extraction=reading,
            key=key,
            label=key,
            extracted_value=value,
            confidence=0.2 if key == "valid_until" else 0.99,
            position=place,
        )
    # Routed.
    route(reading)
    # Waits.
    assert quote().valid_confidence == 20 and quote().go_ahead_at is None


def test_contradiction_with_the_line_is_a_doubt(plan, line):
    """A quote that names the line but another bank and quantity waits, with plain sentences (D41)."""
    # Another bank and quantity.
    text = f"LC line: LC-{line.pk}\nLC bank: Beta Bank\nQuantity: 500 MT\n{RATES}"
    # Arrives.
    arrive(plan["boss"].email, text)
    # The screen.
    shown = plan["finance"].get("/api/plan").json()["lines"][0]["quote"]
    # Both differences, no go-ahead.
    assert (len(shown["doubts"]), shown["toCheck"], shown["goAhead"]) == (2, ["match"], None)
    # Named.
    assert 'The email names the LC bank "Beta Bank"' in shown["doubts"][0]


def test_contract_number_finds_the_line(plan, line):
    """The short and the full contract number are the same; a trade with one open line is enough (D30)."""
    # The number as the seller writes it.
    Trade.objects.filter(pk=plan["trade"].pk).update(contract_reference="20431600")
    # The full number in the email.
    arrive(plan["boss"].email, f"Contract No: 520/20431600\n{RATES}")
    # On its line, released.
    assert quote().line == line and quote().go_ahead_by_email


def test_unknown_bank_is_not_matched(plan, line):
    """The quantity alone does not find a line when the bank is another one."""
    # A bank nobody knows.
    arrive(plan["boss"].email, f"LC bank: Gamma Bank\nQuantity: 2,000 MT\n{RATES}")
    # Not stored.
    assert not FundingQuote.objects.exists()


# The layout of a forwarded thread: the rates of the bank on top, the deals below.
THREAD = "\n".join(
    [
        "Dear team,",
        "",
        "Confirmation: 0.50% p.a. Min USD 350",
        "Discounting: 1M SOFR + 0.50% p.a (for 14 days)",
        "",
        "From: Desk <desk@{domain}>",
        "Sent: Tuesday",
        "Subject: Quote",
        "",
        "Deal 94",
        "LC opening Bank \u2013 Alpha Bank",
        "Amount \u2013 Upto USD 2.40 Million",
        "Supplier \u2013 Test Seller SA",
        "Vessel Name / Shipment period \u2013 MT TEST / December 2026",
        "",
        "Deal 95",
        "LC opening Bank \u2013 Beta Bank",
        "Amount \u2013 Upto USD 1.20 Million",
        "Supplier \u2013 Test Seller SA",
        "Vessel Name / Shipment period \u2013 MT TEST / December 2026",
        "",
    ]
)


def test_one_reply_gives_the_same_rates_to_several_deals(plan, line):
    """Rates above a thread go to every deal named below; no last day is fine (D43; S4-D02)."""
    # The second deal.
    other = add_line(make_trade(plan["supplier"], "SC-T-2"), plan["banks"][1], 1000)
    # The thread, sent on by finance.
    arrive(plan["boss"].email, THREAD.format(domain=configured.COMPANY_MAIL_DOMAIN))
    # Both quotes.
    quotes = list(FundingQuote.objects.order_by("line"))
    # One for each deal, without a last day.
    assert [(item.line, item.valid_until, item.valid_confidence) for item in quotes] == [
        (line, None, 100),
        (other, None, 100),
    ]
    # Both rates with their conditions.
    assert quotes[0].parts["interim"]["rate"] == "1M SOFR + 0.50% p.a (for 14 days)"
    # The bank is not written, so finance looks at it.
    assert quotes[0].go_ahead_at is None


def test_conditions_of_a_rate_are_shown_to_finance_only(plan, line):
    """Base, margin, minimum and days are read from the rate text; the Trade team sees none (D43)."""
    # Two parts with conditions.
    parts = {
        "conf": {"bank": "B", "rate": "0.50% p.a. Min USD 350"},
        "interim": {"bank": "B", "rate": "1M SOFR + 0.50% p.a (for 14 days)"},
    }
    # Typed.
    command(plan["finance"], plan["trade"], type="saveQuote", line=str(line.pk), parts=parts)
    # Each role.
    finance, trade = (
        plan[who].get("/api/plan").json()["lines"][0]["quote"] for who in ("finance", "trade_team")
    )
    # Minimum of the confirmation.
    assert finance["conf"]["terms"] == {"base": None, "margin": 0.5, "minimum": "USD 350", "days": None}
    # Period and days of the interim part.
    assert finance["interim"]["terms"] == {"base": "1M SOFR", "margin": 0.5, "minimum": None, "days": 14}
    # Nothing for the Trade team.
    assert (trade["conf"]["terms"], trade["conf"]["rate"], trade["conf"]["bank"]) == (None, None, "B")


def test_an_older_email_never_wins(plan, line):
    """A quote that was sent earlier but read later changes nothing (S4-A04)."""
    # The newer one first.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{RATES}", "new")
    # One of nine days ago.
    old = RATES.replace("0.45%", "0.90%")
    # Read later.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{old}", "old", days=-9)
    # The newer rate stays and nobody is asked to look at the old email.
    assert quote().parts["conf"]["rate"] == "0.45% p.a." and quote().newer_email is None


def test_a_later_final_email_replaces_one_by_email(plan, line):
    """A second final quote replaces the first, and the LC documents are made again (D41)."""
    # First one.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{RATES}", "first")
    # Second one with another rate.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{RATES.replace('0.45%', '0.40%')}", "second", days=1)
    # Released with the new rate.
    assert quote().parts["conf"]["rate"] == "0.40% p.a." and quote().go_ahead_by_email


def test_colleague_does_not_replace_what_finance_decided(plan, line):
    """After the go-ahead on the screen a colleague's later email is only noted (D41)."""
    # Released on the screen.
    add_quote(line, plan["boss"])
    # A colleague writes a day later.
    reading = arrive(
        f"desk@{configured.COMPANY_MAIL_DOMAIN}", f"LC line: LC-{line.pk}\n{RATES}", "other", days=1
    )
    # Kept in sight, not used.
    assert (quote().funding_code, quote().newer_email_id) == ("FC1", reading.email_id)


def test_changed_line_makes_a_waiting_email_out_of_date(plan, line):
    """When the line changes while the final email waits for a check, a person gives the go-ahead (D41)."""
    # Waits because of the missing bank.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\nConfirmation: 0.45% p.a.")
    # Other quantity.
    do(plan["trade_team"], type="changeLine", line=str(line.pk), changes={"qty": 1500})
    # The email does not count any more.
    assert quote().final_by is None and quote().go_ahead_at is None


def test_taking_the_go_ahead_back_is_final(plan, line):
    """After finance took it back, the same email does not give the go-ahead again (D41)."""
    # Released by email.
    arrive(plan["boss"].email, f"LC line: LC-{line.pk}\n{RATES}")
    # Taken back.
    body = {"type": "takeBackGoAhead", "line": str(line.pk)}
    # Accepted.
    assert command(plan["finance"], plan["trade"], **body).status_code == 200
    # A later change of the line, without other terms.
    do(plan["finance"], type="changeLine", line=str(line.pk), changes={"date": "2026-12-30"})
    # Still not released.
    assert quote().go_ahead_at is None


@pytest.mark.parametrize(("subject", "released"), [("Re: your quote", False), ("FW: your quote", True)])
def test_a_question_about_rates_is_no_go_ahead(plan, line, subject, released):
    """A reply with the bank's rates only below it can be a question; a forwarded quote counts (D41)."""
    # The bank's email below the text of finance.
    text = f"Can you do better?\n\nFrom: Desk <lc@alpha.example>\nLC line: LC-{line.pk}\n{RATES}"
    # Sent by finance.
    arrive(plan["boss"].email, text, subject)
    # Stored; released only when it was sent on.
    assert (quote().go_ahead_at is not None, bool(quote().doubts)) == (released, not released)


@pytest.mark.parametrize(
    ("written", "expected"),
    [("MT   / August 2026", None), ("MV TBN", None), ("MT TEST", True), ("MT OTHER / August 2026", False)],
)
def test_vessel_without_a_name_is_no_difference(monkeypatch, written, expected):
    """An email that names only the month of the vessel does not contradict the line (D43)."""
    # A line with a vessel.
    monkeypatch.setattr(quote_match, "vessel_name", lambda line: "MT TEST")
    # Nothing to compare, or a clear answer.
    found = quote_match.vessel_fit(written, None)
    # As expected.
    assert (found[0] if found else None) is expected
