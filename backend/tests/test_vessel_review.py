"""Module: tests / the accepted answers of Step 3.
Limits, the port choice, a nomination reviewed before its contract, a Q88 that comes later, files
that cannot be read and forwarded emails. Every document, name and number is made up.
Scope: SOW step 3; defaults Q6, Q7, Q8, Q-S3-A02-1, Q-S3-A02-2, Q-S3-A04-1, Q-S3-F03-1, Q-S3-F04-1,
Q-S3-F06-1, Q-S3-M01-1, Q-S3-M03-1, Q-S4-D04-1
"""

from datetime import date, datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.masters.models import Port
from apps.trades.models import Stage
from apps.vessels import compliance, figures, forwarded, limits
from apps.vessels.models import VesselEvent, VesselNomination
from tests.conftest import DATA
from tests.test_links import VN_TEXT, VU_TEXT, arrive, patch, row_of
from tests.test_step_3 import (  # noqa: F401 - shared fixtures
    accept_lines,
    act,
    api,
    check_fields,
    confident,
    detail,
    nominate,
    results,
    set_setting,
    trade,
)

# The nomination email without its Q88; it names another IMO number.
EMAIL_ONLY = (DATA / "vessel_email_only.txt").read_text(encoding="utf-8")
# Header block of a forwarded email.
BLOCK = (DATA / "forwarded_header.txt").read_text(encoding="utf-8")


def facts(**values) -> compliance.Facts:
    """Facts with made-up defaults."""
    # What the caller does not give.
    base = {
        "values": {},
        "need_mt": 5100,
        "on_date": date(2025, 9, 20),
        "on_label": "the ETA",
        "societies": (),
    }
    # Both.
    return compliance.Facts(**base | values)


def field_of(data: dict, key: str) -> dict:
    """One vessel field of the newest nomination."""
    # By key.
    return next(item for item in data["nominations"][0]["fields"] if item["key"] == key)


def upload(client, name: str, content: bytes, trade_id) -> object:
    """Upload one Q88 by hand."""
    # The file.
    file = SimpleUploadedFile(name, content, content_type="application/octet-stream")
    # Sent as the screen does.
    return client.post("/api/uploads", {"file": file, "kind": "q88", "trade": str(trade_id)})


@pytest.mark.parametrize(
    ("text", "tonnes", "metres"),
    [
        ("7,100 m3 / 6,500 MT", 6500, 7100),
        ("6,500 MT (7,100 cbm at 98%)", 6500, 7100),
        ("MT: 6,500", 6500, None),
        ("12,000 cubic metres", None, 12000),
        ("6,500", None, None),
    ],
)
def test_capacity_is_read_in_its_own_unit(text, tonnes, metres):
    """Each unit keeps its own figure and nothing is converted."""
    # Both units.
    assert (figures.amount_in(text, "mt"), figures.amount_in(text, "m3")) == (tonnes, metres)


def test_capacity_with_both_units_is_compared_in_tonnes():
    """The figure in MT decides, also when cubic metres come first."""
    # Too small in MT although the cubic metres are above the quantity.
    line = compliance.check_capacity(facts(values={"cargo_capacity_m3": "5,400 m3 / 4,900 MT"}))
    # Flagged.
    assert line.result == "flag"


@pytest.mark.parametrize(
    ("text", "result"),
    [
        ("Test Club, 20/02/2026", "pass"),
        ("Test Club, 20 Feb 2025 to 20 Feb 2026", "pass"),
        ("Test Club, Feb 20, 2026", "pass"),
        ("Test Club, 19/09/2025", "flag"),
        ("Test Club", "hand"),
        ("", "flag"),
    ],
)
def test_insurance_uses_the_last_date_in_the_text(text, result):
    """The expiry is read inside the text; a range ends on its last date."""
    # The other cover is valid.
    values = {"insurance_status": text, "hm_insurance": "Test Hull, 20 February 2026"}
    # Judged on 20 September 2025.
    assert compliance.check_insurance(facts(values=values)).result == result


def test_age_and_demurrage_follow_the_admin_limits():
    """No limit gives a hand line; a limit is compared with the value read."""
    # Built 2005, 18,000 per day.
    values = {"built_year": "March 2005", "demurrage": "USD 18,000 per day"}
    # No limits.
    assert {limits.check_age(facts(values=values)).result, limits.check_demurrage(facts()).result} == {"hand"}
    # Exactly at the age limit, above the demurrage limit.
    tight = facts(values=values, max_age=20, max_demurrage=17999)
    # Compared.
    assert (limits.check_age(tight).result, limits.check_demurrage(tight).result) == ("pass", "flag")


def test_admin_sets_the_demurrage_limit(trade, api, mail_world, confident):  # noqa: F811
    """The limit an administrator saves is the one the checklist uses."""
    # Nomination.
    nominate(mail_world)
    # By hand while empty.
    assert results(detail(api, trade))["demurrage"] == "hand"
    # Limit below the rate read.
    set_setting("vessel_max_demurrage_usd", "15000")
    # Flagged.
    assert results(detail(api, trade))["demurrage"] == "flag"


def test_port_difference_with_the_contract_is_flagged(trade, api, mail_world, confident):  # noqa: F811
    """The nomination's port is compared with the contract's and never corrected."""
    # Another contract port.
    trade.discharge_port = "Haldia"
    # Saved.
    trade.save()
    # Nomination for Kandla.
    nominate(mail_world)
    # Screen.
    data = detail(api, trade)
    # Flagged, value as written.
    assert (results(data)["port"], data["nominations"][0]["dischargePort"]) == ("flag", "Kandla")


def test_empty_vessel_field_is_filled_not_ticked(trade, api, mail_world, confident):  # noqa: F811
    """A field that was not found cannot be ticked; the approval names it until it is filled."""
    # No flag in this nomination.
    mail_world["drop"]("Vessel nomination", VN_TEXT.replace("Flag: Testland\n", ""))
    # Read it.
    mail_world["intake"].poll()
    # Marked as not found.
    assert field_of(detail(api, trade), "flag")["found"] is False
    # A tick is refused.
    assert act(api, trade, {"type": "checkField", "doc": "q88", "key": "flag"}).status_code == 409
    # The approval names the field.
    assert "Fill in: Flag" in act(api, trade, {"type": "approveStep", "step": 3}).json()["detail"]
    # Filled by hand.
    body = {"type": "editField", "doc": "q88", "key": "flag", "value": "Not given"}
    # Accepted and marked as typed.
    row = field_of(act(api, trade, body).json(), "flag")
    # Typed by a person.
    assert (row["checked"], row["manual"]) == (True, True)


def test_port_is_chosen_from_the_master(trade, api, mail_world, confident):  # noqa: F811
    """The port stays as written; the user picks the master record that holds the code."""
    # Two ports, one of them load only.
    port = Port.objects.create(name="Kandla", code="TSTKDL")
    # Not offered for discharge.
    load = Port.objects.create(name="Kandla Load", kind=Port.Kind.LOAD)
    # Nomination.
    nominate(mail_world)
    # Suggested, not chosen.
    row = field_of(detail(api, trade), "portMaster")
    # Nothing chosen yet.
    assert (row["value"], row["raw"], row["checked"]) == ("", str(port.pk), False)
    # Approval asks for it.
    assert "port master" in act(api, trade, {"type": "approveStep", "step": 3}).json()["detail"]
    # A load port is refused.
    body = {"type": "editField", "doc": "q88", "key": "portMaster", "value": str(load.pk)}
    # 422.
    assert act(api, trade, body).status_code == 422
    # The right one.
    item = act(api, trade, body | {"value": str(port.pk)}).json()["nominations"][0]
    # Code shown, text as written.
    assert (item["portCode"], item["portName"], item["dischargePort"]) == ("TSTKDL", "Kandla", "Kandla")


def test_new_port_needs_a_new_choice(trade, api, mail_world, confident):  # noqa: F811
    """An accepted port change clears the earlier choice and the reason for the earlier port."""
    # One port.
    port = Port.objects.create(name="Kandla")
    # Nomination.
    nominate(mail_world)
    # Chosen.
    act(api, trade, {"type": "editField", "doc": "q88", "key": "portMaster", "value": str(port.pk)})
    # The record.
    item = VesselNomination.objects.get()
    # Chosen port.
    assert item.port == port
    # A port change arrives.
    event = VesselEvent.objects.create(
        nomination=item, kind="portchange", event_at=item.created_at, port="Haldia"
    )
    # Accepted.
    act(api, trade, {"type": "acceptPortChange", "event": str(event.pk)})
    # No choice any more.
    assert VesselNomination.objects.get().port is None


def test_nomination_is_reviewed_before_the_contract(trade, api, mail_world, confident):  # noqa: F811
    """Fields and reasons are accepted during Step 2; only the approval waits."""
    # The contract is not approved yet.
    trade.stage = Stage.CONTRACT
    # Saved.
    trade.save()
    # Nomination arrives first.
    nominate(mail_world)
    # Reviewed now.
    check_fields(api, trade)
    # Reasons too.
    accept_lines(api, trade, "insurance", "age", "demurrage")
    # Approval waits for Step 2.
    answer = act(api, trade, {"type": "approveStep", "step": 3})
    # Plain refusal.
    assert (answer.status_code, answer.json()["code"]) == (409, "STEP_NOT_OPEN")


def test_later_q88_joins_the_nomination(trade, api, mail_world, confident):  # noqa: F811
    """A Q88 of the same vessel completes the nomination; another IMO number is shown for a pick."""
    # The email names the vessel with another IMO number.
    arrive(mail_world, "Vessel nomination", EMAIL_ONLY)
    # A value the user typed.
    act(api, trade, {"type": "editField", "doc": "q88", "key": "flag", "value": "Typedland"})
    # The Q88 comes later.
    arrive(mail_world, "Q88", VN_TEXT)
    # Still one nomination.
    data = detail(api, trade)
    # Pending, not substituted.
    assert [item["status"] for item in data["nominations"]] == ["pending"]
    # The Q88 value is used and the email value is shown.
    assert (data["nominations"][0]["imo"], data["nominations"][0]["emailImo"]) == ("9100009", "9074729")
    # Flagged until picked.
    assert results(data)["imo"] == "flag"
    # The typed value is offered next to the Q88 value.
    assert field_of(data, "flag")["bodyValue"] == "Typedland"
    # The user picks the Q88 number.
    data = act(api, trade, {"type": "pickValue", "doc": "q88", "key": "imo_number", "from": "pdf"}).json()
    # Settled.
    assert (results(data)["imo"], data["nominations"][0]["emailImo"]) == ("pass", None)


def test_another_vessel_is_still_a_substitute(trade, api, mail_world, confident):  # noqa: F811
    """A nomination that names another vessel takes the place of the open one."""
    # First vessel.
    nominate(mail_world)
    # Another vessel for the same contract.
    nominate(mail_world, "vessel_nomination_flagged.txt", "New nomination")
    # The earlier one is kept.
    states = [item["status"] for item in detail(api, trade)["nominations"]]
    # Newest first.
    assert states == ["pending", "substituted"]


def test_unlinking_a_later_q88_puts_the_first_reading_back(trade, api, mail_world, confident):  # noqa: F811
    """The nomination stays on its trade with the values of its own email."""
    # Email, then the Q88.
    first = arrive(mail_world, "Vessel nomination", EMAIL_ONLY)
    # Later document.
    later = arrive(mail_world, "Q88", VN_TEXT)
    # The first one cannot leave alone.
    assert patch(api, f"in-{first.pk}", {"trade": None}).status_code == 409
    # The Q88 leaves.
    assert patch(api, f"in-{later.pk}", {"trade": None}).status_code == 200
    # The record.
    item = VesselNomination.objects.get()
    # Values of the first email again.
    assert (item.trade_id, item.imo_number, item.earlier_extraction) == (trade.pk, "9074729", None)


def test_unreadable_q88_is_kept_for_typing(trade, api, mail_world, confident):  # noqa: F811
    """An old Word file is stored with the open nomination; a program is refused."""
    # Nomination by email.
    arrive(mail_world, "Vessel nomination", EMAIL_ONLY)
    # Old Word file.
    assert upload(api, "q88.doc", b"\xd0\xcf\x11\xe0 made up", trade.pk).status_code == 201
    # One nomination, with what the email gave and the rest empty.
    item = detail(api, trade)["nominations"][0]
    # Name kept, file shown.
    assert (item["vesselName"], bool(item["q88Doc"])) == ("MT Test Star", True)
    # Never a program.
    assert upload(api, "q88.exe", b"MZ", trade.pk).status_code == 422


def test_eta_update_withdraws_the_insurance_reason(trade, api, mail_world, confident):  # noqa: F811
    """A reason given for the earlier arrival date does not cover the new one."""
    # Nomination.
    nominate(mail_world)
    # Reasons for the hand lines.
    accept_lines(api, trade, "insurance", "demurrage")
    # New ETA.
    nominate(mail_world, "vessel_update_eta.txt", "ETA update")
    # Only the other reason stays.
    assert list(detail(api, trade)["accepted"]) == ["demurrage"]


def test_forwarded_email_waits_for_a_user(trade, api, mail_world, confident):  # noqa: F811
    """A forward links only after a user confirms, with the original sender and date."""
    # Nomination.
    nominate(mail_world)
    # A colleague forwards the update; it gives no date of its own.
    body = BLOCK + VU_TEXT.replace("Date: 25 September 2025\n", "")
    # Arrives.
    email = arrive(mail_world, "FW: ETA update MT Test Star", body)
    # Waiting, with the trade offered.
    row = row_of(api, f"in-{email.pk}")
    # Not linked, and the reason is plain.
    assert (row["linkState"], row["candidates"]) == ("none", [str(trade.pk)])
    # Says why.
    assert "forwarded" in row["unlinkedReason"]
    # Nothing on the timeline yet.
    assert not VesselEvent.objects.filter(kind="eta").exists()
    # The user confirms the trade.
    assert patch(api, f"in-{email.pk}", {"trade": str(trade.pk)}).status_code == 200
    # The event.
    event = detail(api, trade)["vesselEmails"][-1]
    # Original sender and day, and who forwarded it.
    assert (event["from"], event["t"][:10], event["dateUnsure"]) == (
        "agent@port.example",
        "2025-09-22",
        False,
    )
    # The colleague is named.
    assert event["forwardedBy"] == email.sender
    # The original date counts as the event date.
    assert VesselEvent.objects.get(kind="eta").event_at.date() == date(2025, 9, 22)


def test_forward_without_a_date_is_marked(trade, api, mail_world, confident):  # noqa: F811
    """The forward date is used and the event says so."""
    # Nomination.
    nominate(mail_world)
    # No header block.
    email = arrive(mail_world, "Fwd: ETA update", VU_TEXT)
    # Confirmed by a user.
    patch(api, f"in-{email.pk}", {"trade": str(trade.pk)})
    # Marked.
    assert detail(api, trade)["vesselEmails"][-1]["dateUnsure"] is True


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Mon, Sep 22, 2025 at 1:05 PM", (2025, 9, 22, 13, 5)),
        ("22-09-2025 12:30 am", (2025, 9, 22, 0, 30)),
        ("22 September 2025", (2025, 9, 22, 0, 0)),
    ],
)
def test_original_date_is_read_in_usual_forms(line, expected):
    """Month first, numeric and long dates, on both clocks."""
    # Read.
    found = forwarded.moment_of(line)
    # Same wall-clock time.
    assert found.replace(tzinfo=None) == datetime(*expected)


def test_unreadable_original_date_is_empty():
    """A date that cannot be read is never guessed."""
    # Sender readable, date not.
    found = forwarded.original_of("From: Port Agent\nSent: last Monday\n")
    # Name as written, no date.
    assert (found.sender, found.sent_at) == ("Port Agent", None)
