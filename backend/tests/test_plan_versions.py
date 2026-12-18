"""Module: tests / versions of the LC plan Excel file.
The columns are chosen once; every later version is read by itself; a clear change is applied, a line
given to the bank stays, and a person decides about conflicts, unclear values and missing lines.
Scope: decision D31; DEV_CHANGES section 1
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.core.models import AuditEntry
from apps.core.providers import file_store
from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail
from apps.masters.models import AppSetting
from apps.plan.columns import SETTING
from apps.plan.models import LCLine, PlanChange, PlanVersion
from apps.plan.sources import recognise
from apps.plan.versions import on_lc_plan
from tests.helpers import client_for
from tests.plan_helpers import (  # noqa: F401 - the fixture is used by name
    TITLES,
    do,
    make_trade,
    only_line,
    plan,
    plan_file,
    questions,
    read,
    row,
    upload,
)


def test_columns_are_chosen_once(plan):
    """The first file waits until a user names the columns; the next version is read by itself (S4-D01)."""
    # Nobody chose the columns yet.
    AppSetting.objects.filter(key=SETTING).delete()
    # First file.
    screen = read(plan, row())
    # Waiting, with the first rows of the file to choose from.
    assert screen["versions"][0]["status"] == "needsColumns" and screen["lines"] == []
    # The titles are in the third row.
    assert screen["columns"]["sheets"][0]["rows"][2][:2] == ["LC Date", "LC Bank"]
    # The choice.
    body = {"version": screen["columns"]["version"], "sheet": "Sheet", "headerRow": 3, "columns": TITLES}
    # Only finance chooses.
    assert do(plan["trade_team"], type="mapColumns", **body).status_code == 403
    # Without the bank column it is refused.
    gap = do(plan["finance"], type="mapColumns", **body | {"columns": TITLES | {"bank": ""}})
    # Named.
    assert gap.status_code == 422 and "LC bank" in gap.json()["detail"]
    # Complete.
    screen = do(plan["finance"], type="mapColumns", **body).json()
    # Read: the total row is no line.
    assert [line["qty"] for line in screen["lines"]] == [1000.0] and screen["columns"] is None
    # The next version needs nobody.
    assert read(plan, row(qty=1200))["lines"][0]["qty"] == 1200.0


def test_a_renamed_column_waits_again(plan):
    """A version without one of the chosen titles names it and changes nothing (S4-D01)."""
    # First version.
    read(plan, row())
    # Same plan with another title.
    content = plan_file(row(qty=1500), titles=TITLES | {"bank": "Opening bank"})
    # Uploaded.
    upload(plan["finance"], content)
    # The screen.
    screen = plan["finance"].get("/api/plan").json()
    # The missing title is named, the lines stay.
    assert (screen["versions"][0]["reason"], screen["columns"]["missing"], screen["lines"][0]["qty"]) == (
        "These columns are not in the file: LC Bank.",
        ["LC Bank"],
        1000.0,
    )


def test_first_version_fills_the_line(plan):
    """Date, bank, supplier, vessel, quantity, rate and payment come from the file
    (S4-O01, S4-F01, S4-F02).
    """
    # One row.
    line = read(plan, row())["lines"][0]
    # Records of the masters.
    assert (line["bank"], line["supplier"]) == (str(plan["banks"][0].pk), str(plan["supplier"].pk))
    # Values; the line is free until a user links it.
    assert [line[key] for key in ("date", "vessel", "qty", "rate", "value", "state")] == [
        "2026-12-20",
        "MT TEST",
        1000.0,
        1174.0,
        1174000.0,
        "free",
    ]
    # Payment in plain words.
    assert line["payment"] == {"kind": "usance", "days": 180, "text": "180 days from BL"}


def test_new_version_applies_a_clear_change(plan):
    """A changed value is put on the same line, listed, and kept in the history (S4-A02, S4-A08)."""
    # First version.
    read(plan, row(), row(bank="Beta Bank", qty=500))
    # The first line.
    line = LCLine.objects.get(quantity_mt=1000)
    # Another bank and date in the second version.
    screen = read(plan, row(qty=1100), row(bank="Beta Bank", qty=500))
    # Still two lines, the first one changed.
    assert [item["qty"] for item in screen["lines"]] == [1100.0, 500.0]
    # Shown as a change.
    assert [(item["line"], item["from"], item["to"], item["result"]) for item in screen["changes"]] == [
        (str(line.pk), "1000", "1100", "Applied")
    ]
    # In the history, by the system.
    history = plan["finance"].get(f"/api/plan/lines/{line.pk}").json()["history"]
    # Old and new value.
    assert ("System", f"LC-{line.pk}: changed Quantity (MT) (1000 to 1100)") in [
        (item["who"], item["what"]) for item in history
    ]


def test_line_at_the_bank_is_not_changed(plan):
    """A new version never changes a line whose application the bank has (D32; S4-A02)."""
    # First version.
    read(plan, row())
    # At the bank.
    LCLine.objects.update(given_on=timezone.localdate())
    # Second version with another quantity.
    screen = read(plan, row(qty=1100))
    # Old quantity, and the reason.
    assert (screen["lines"][0]["qty"], screen["changes"][0]["result"], screen["changes"][0]["why"]) == (
        1000.0,
        "Not updated",
        "The LC application was already given to the bank.",
    )


@pytest.mark.parametrize(("yes", "qty", "result"), [(True, 1200.0, "Applied"), (False, 1050.0, "Kept")])
def test_conflict_is_decided_by_a_person(plan, yes, qty, result):
    """A value a person changed is replaced only when a user says so, and is asked once (S4-A02)."""
    # First version.
    read(plan, row())
    # Changed by hand.
    do(plan["trade_team"], type="changeLine", line=str(only_line().pk), changes={"qty": 1050})
    # Another value in the plan.
    screen = read(plan, row(qty=1200))
    # Asked, and nothing changed yet.
    assert (screen["changes"][0]["question"], screen["lines"][0]["qty"]) == ("conflict", 1050.0)
    # Answered.
    screen = do(plan["trade_team"], type="answerChange", change=screen["changes"][0]["id"], yes=yes).json()
    # As decided.
    assert (screen["lines"][0]["qty"], screen["changes"][0]["result"]) == (qty, result)
    # The same value in the next version.
    read(plan, row(qty=1200, rate=1180))
    # Not asked again.
    assert questions() == []


def test_unclear_value_waits_for_a_person(plan):
    """A date that can be read two ways is not used until finance says it is right (S4-A02)."""
    # First version.
    read(plan, row())
    # 5 June or 6 May.
    screen = read(plan, row(date="05/06/2027"))
    # The question.
    change = screen["changes"][0]
    # Old date still on the line.
    assert (change["question"], screen["lines"][0]["date"]) == ("lowConfidence", "2026-12-20")
    # Only finance decides about the LC date.
    body = {"type": "answerChange", "change": change["id"], "yes": True}
    # Trade is refused.
    assert do(plan["trade_team"], **body).status_code == 403
    # Finance.
    assert do(plan["finance"], **body).json()["lines"][0]["date"] == "2027-06-05"
    # Answered once only.
    assert do(plan["finance"], **body).json()["code"] == "PLAN_ANSWERED"


def test_unreadable_value_of_a_new_line_is_asked(plan):
    """A new line is made with what is clear; the bank that is not in the master is asked for (S4-A02)."""
    # A bank nobody knows.
    screen = read(plan, row(bank="Gamma Bank"))
    # The line has no bank, only the written name.
    assert (screen["lines"][0]["bank"], screen["lines"][0]["bankText"]) == (None, "Gamma Bank")
    # A question about the bank that cannot be answered with yes.
    asked = next(item for item in screen["changes"] if item["question"])
    # No button for yes.
    assert (asked["what"], asked["ask"], asked["yes"]) == ("LC bank", "This value could not be read.", None)
    # Yes is refused on the server too.
    answer = do(plan["finance"], type="answerChange", change=asked["id"], yes=True)
    # Plain message.
    assert (answer.status_code, answer.json()["code"]) == (409, "PLAN_NO_VALUE")


@pytest.mark.parametrize(("yes", "left"), [(True, 1), (False, 2)])
def test_missing_line_is_never_removed_by_itself(plan, yes, left):
    """A line that is not in the new version stays until a user removes it (S4-A02)."""
    # Two lines.
    read(plan, row(), row(bank="Beta Bank", qty=500))
    # One of them.
    screen = read(plan, row())
    # Both still there, one asked about.
    assert len(screen["lines"]) == 2 and questions() == [("", "missing")]
    # Answered.
    change = PlanChange.objects.get(question="missing")
    # Removed or kept.
    screen = do(plan["trade_team"], type="answerChange", change=str(change.pk), yes=yes).json()
    # Lines after it.
    assert len(screen["lines"]) == left
    # The next version without it asks nothing more.
    read(plan, row(qty=1001))
    # No question.
    assert questions() == []


def test_vessel_question_can_be_answered_on_a_linked_line(plan):
    """The plan names the other vessel of the trade after a person chose one: yes takes the plan's."""
    # Second vessel of the trade.
    other = plan["trade"].nominations.create(vessel_name="MT TEST MOON", status="approved")
    # First version, with the vessel still open.
    read(plan, row(vessel="TBN"))
    # Linked, with the second vessel chosen by hand.
    for changes in ({"trade": str(plan["trade"].pk)}, {"vessel": str(other.pk)}):
        # One change each.
        do(plan["trade_team"], type="changeLine", line=str(only_line().pk), changes=changes)
    # Now the plan names the first one.
    screen = read(plan, row(vessel="MT TEST"))
    # Asked; the person's choice stays meanwhile.
    assert (questions(), screen["lines"][0]["vessel"]) == ([("vessel", "conflict")], "MT TEST MOON")
    # Yes.
    body = {"type": "answerChange", "change": screen["changes"][0]["id"], "yes": True}
    # Accepted.
    screen = do(plan["trade_team"], **body).json()
    # The vessel of the plan, as a vessel of the trade.
    first = plan["trade"].nominations.get(vessel_name="MT TEST")
    # Name and record.
    assert (screen["lines"][0]["vessel"], screen["lines"][0]["nomination"]) == ("MT TEST", str(first.pk))


def test_lines_are_paired_by_what_the_last_plan_said(plan):
    """Rows in another order, and a line a person changed, still find their line."""
    # Two lines of one bank.
    read(plan, row(), row(qty=500, vessel="MT TEST MOON"))
    # Line of the second vessel.
    moon = LCLine.objects.get(vessel_text="MT TEST MOON")
    # A person moves its bank.
    changes = {"bank": str(plan["banks"][1].pk)}
    # Changed.
    do(plan["trade_team"], type="changeLine", line=str(moon.pk), changes=changes)
    # Other order, another quantity.
    read(plan, row(qty=600, vessel="MT TEST MOON"), row())
    # Read again.
    moon.refresh_from_db()
    # The plan's quantity, the person's bank, and no third line.
    assert (float(moon.quantity_mt), moon.bank, LCLine.objects.count()) == (600.0, plan["banks"][1], 2)


def mailed(sender: str, received_at, *rows) -> Extraction:
    """A plan email as the mailbox stores it."""
    # The email.
    email = InboundEmail.objects.create(
        graph_message_id=f"m-{sender}-{received_at}", sender=sender, subject="Update", received_at=received_at
    )
    # Its file.
    item = Attachment.objects.create(
        email=email,
        filename="december.xlsx",
        blob_path=file_store().save("mail", "december.xlsx", plan_file(*rows)),
        sha256=f"{sender}{received_at}",
    )
    # The reading that starts the import.
    return Extraction.objects.create(email=email, attachment=item, kind=DocumentKind.LC_PLAN, reader="excel")


def test_plan_emails_of_the_company_only(plan):
    """A plan from another domain, the same file again or an older one is kept but not used."""
    # Address of finance.
    ours, now = plan["boss"].email, datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
    # A file with the known columns is recognised without the AI, from the company only.
    first, outside = mailed(ours, now, row()), mailed("x@broker.example", now, row(qty=9))
    # By sender.
    assert [recognise(item.email) for item in (first, outside)] == [DocumentKind.LC_PLAN, None]
    # All of them arrive.
    used = [
        on_lc_plan(item).status for item in (first, outside, mailed(ours, now - timedelta(1), row(qty=8)))
    ]
    # Only the first is used.
    assert used == ["inUse", "notUsed", "notUsed"] and float(only_line().quantity_mt) == 1000.0
    # Each reason is stored.
    reasons = list(PlanVersion.objects.filter(status="notUsed").values_list("reason", flat=True))
    # Plain words.
    assert reasons == [
        "A newer version is already in use.",
        "It came from outside the company. Finance can put it in use here.",
    ]
    # And in the audit log.
    assert AuditEntry.objects.filter(action="PLAN_NOT_USED").count() == 2


def test_same_file_again_changes_nothing(plan):
    """The same file uploaded twice is not read again."""
    # One file.
    content = plan_file(row())
    # Twice.
    for _time in range(2):
        # Uploaded.
        upload(plan["finance"], content)
    # The newest one.
    newest = PlanVersion.objects.first()
    # Not used.
    assert (newest.status, newest.reason) == ("notUsed", "It is the same file as version 1.")


def test_a_broken_file_says_what_to_do(plan):
    """A file that is no Excel file gives a plain reason and no error page."""
    # Not an Excel file.
    upload(plan["finance"], b"made-up")
    # Kept with its reason.
    assert PlanVersion.objects.get().reason == "The plan could not be opened. Save it as an .xlsx file."


def test_a_plan_never_waits_for_a_trade(plan):
    """In the mailbox a plan has its own type and no missing link."""
    # One version.
    read(plan, row())
    # Its row.
    mail = plan["finance"].get("/api/mails").json()[0]
    # Done without a trade.
    assert [mail[key] for key in ("type", "trade", "state", "step")] == ["plan", None, "done", None]


def test_plan_file_needs_the_right_of_the_plan(plan, make_user):
    """A user with no role can neither open the plan nor its file (S4-A02)."""
    # One version.
    read(plan, row())
    # No role.
    nobody = client_for(make_user())
    # Its file.
    url = f"/api/files/att-{Attachment.objects.get().pk}"
    # Refused or not found, never served.
    assert nobody.get("/api/plan").status_code == 403 and nobody.get(url).status_code in (403, 404)
    # Served to Audit.
    assert plan["audit"].get(url).status_code == 200


def test_two_lines_of_one_bank_on_one_trade(plan):
    """One trade can have several LCs at the same bank (S4-M04, P-M20, S5-A03)."""
    # Same bank, two dates.
    screen = read(plan, row(), row(qty=990, date=row()["date"] + timedelta(7)))
    # Linked together.
    ids = [line["id"] for line in screen["lines"]]
    # One action.
    do(plan["trade_team"], type="linkLines", trade=str(plan["trade"].pk), lines=ids)
    # The trade screen.
    shown = plan["finance"].get(f"/api/trades/{plan['trade'].pk}").json()
    # Both lines and both drafts.
    assert ([line["id"] for line in shown["lines"]], len(shown["packs"])) == (ids, 2)
    # 1,990 of 2,000 MT is within 2 percent.
    assert shown["lineTotals"] == {"total": 1990.0, "low": 1960.0, "high": 2040.0, "ok": True, "text": None}
    # A trade of another seller gets no suggestion.
    assert make_trade(plan["supplier"], "SC-T-2") and shown["suggestedLines"] == []
