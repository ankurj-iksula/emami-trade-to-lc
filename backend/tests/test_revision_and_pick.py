"""Module: tests / email-against-file values and revised documents.
A TC whose attached file and email body disagree keeps the file value and asks the user to pick
(default Q2); the field is not checked until they do. A second TC with the same number and other
values is held as a pending revision (default Q1): rejecting it changes nothing, accepting it
replaces the reading and puts the trade back on Step 1. Contract fields are edited through the same
field commands with doc "contract".
Scope: BRD S1-A01, S1-D01, S2-D02, S2-W05; defaults Q1, Q2, Q5
"""

import io

import docx
import pytest

from apps.masters.models import AppSetting
from apps.trades.models import Stage, Trade
from tests.test_steps_1_2 import SC_BODY, TC_BODY, act, approve_step_1

# Revised TC text: same number, other quantity.
REVISED_TC = TC_BODY.replace("5,000 MT", "6,000 MT")


def word_file(text: str) -> bytes:
    """Purpose:  A small Word file holding the given lines (test data, made in memory).
    Inputs:   text - lines.
    Output:   the .docx bytes.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Empty document.
    document = docx.Document()
    # One paragraph per line.
    for line in text.splitlines():
        # Add it.
        document.add_paragraph(line)
    # In-memory file.
    buffer = io.BytesIO()
    # Write it.
    document.save(buffer)
    # Bytes.
    return buffer.getvalue()


@pytest.fixture
def two_source_trade(mail_world):
    """Purpose:  A trade whose email body says another price than its attached file.
    Inputs:   mail_world - fixture.
    Output:   the trade.
    Errors:   none.
    Security: test data only.
    Scope:    default Q2
    """
    # Every field needs a click.
    AppSetting.objects.filter(key="confidence_high").update(value="101")
    # Body with another price.
    body = TC_BODY.replace("USD 1,174.00 PMT", "USD 1,180.00 PMT")
    # Email with the file attached.
    mail_world["drop"]("Trade confirmation TST-TC-001", body, (("tc.docx", word_file(TC_BODY)),))
    # Read it.
    mail_world["intake"].poll()
    # The trade.
    return Trade.objects.get(tc_reference="TST-TC-001")


def field(client, trade, key: str, part: str = "tcFields") -> dict:
    """Purpose:  One field of the trade screen.
    Inputs:   client; trade; key - field key; part - the screen part.
    Output:   the field dict.
    Errors:   StopIteration when it is missing.
    Security: test data only.
    Scope:    tooling
    """
    # First field with that key.
    return next(f for f in client.get(f"/api/trades/{trade.pk}").json()[part] if f["key"] == key)


def revise(client, trade, accept: bool, reason: str) -> int:
    """Purpose:  Send one decideRevision command.
    Inputs:   client; trade; accept - the decision; reason - the reason.
    Output:   the status code.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One command.
    return act(client, trade, {"type": "decideRevision", "accept": accept, "reason": reason}).status_code


def send_revision(mail_world, subject: str) -> None:
    """Purpose:  Deliver the revised TC.
    Inputs:   mail_world - fixture; subject - email subject.
    Output:   none.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Email arrives.
    mail_world["drop"](subject, REVISED_TC)
    # Read it.
    mail_world["intake"].poll()


def test_file_value_wins_and_body_value_waits_for_a_pick(two_source_trade, api):
    """The file price is used, the body price is shown, and the field is open until the user picks."""
    # Client.
    client, _ = api
    # Price as shown.
    price = field(client, two_source_trade, "price")
    # File value, body value, not checked.
    assert (price["value"], price["bodyValue"], price["checked"]) == (
        "USD 1,174.00 PMT",
        "USD 1,180.00 PMT",
        False,
    )
    # Pick the email value.
    pick = {"type": "pickValue", "doc": "tc", "key": "price", "from": "body"}
    # Accepted.
    assert act(client, two_source_trade, pick).status_code == 200
    # Price after the pick.
    price = field(client, two_source_trade, "price")
    # Body value used, nothing left to pick, checked.
    assert (price["value"], price["bodyValue"], price["checked"]) == ("USD 1,180.00 PMT", None, True)
    # A second pick has nothing to pick.
    assert act(client, two_source_trade, pick).status_code == 409


def test_unknown_document_and_source_are_refused(two_source_trade, api):
    """A field command for an unknown document or an unknown source is refused with 422."""
    # Client.
    client, _ = api
    # Unknown document.
    bad_doc = {"type": "checkField", "doc": "invoice", "key": "price"}
    # Refused.
    assert act(client, two_source_trade, bad_doc).status_code == 422
    # Unknown source.
    bad_source = {"type": "pickValue", "key": "price", "from": "fax"}
    # Refused.
    assert act(client, two_source_trade, bad_source).status_code == 422


def test_revised_tc_is_held_and_rejected_with_a_reason(new_trade, api, mail_world):
    """A different TC with the same number waits; rejecting needs a reason and keeps the trade."""
    # Client.
    client, _ = api
    # Step 1 done.
    approve_step_1(client, new_trade)
    # Revised TC arrives.
    send_revision(mail_world, "Trade confirmation TST-TC-001 rev")
    # No second trade.
    assert Trade.objects.count() == 1
    # Held on the trade.
    assert client.get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"]["kind"] == "tc"
    # A reason is required.
    assert revise(client, new_trade, False, "") == 422
    # Rejected with a reason.
    assert revise(client, new_trade, False, "Old terms") == 200
    # Nothing waits any more.
    assert client.get(f"/api/trades/{new_trade.pk}").json()["pendingRevision"] is None
    # Nothing left to decide.
    assert revise(client, new_trade, True, "x") == 409


def test_accepted_revision_reopens_step_1_with_new_values(new_trade, api, mail_world):
    """Accepting a revised TC replaces the reading and puts the trade back on Step 1."""
    # Client.
    client, _ = api
    # Step 1 done.
    approve_step_1(client, new_trade)
    # Revised TC arrives.
    send_revision(mail_world, "Trade confirmation TST-TC-001 rev 2")
    # Accepted.
    assert revise(client, new_trade, True, "Broker fix") == 200
    # Fresh copy.
    new_trade.refresh_from_db()
    # Back on Step 1.
    assert new_trade.stage == Stage.CONFIRMATION
    # New quantity shown.
    assert field(client, new_trade, "quantity")["value"] == "6,000 MT"


def test_contract_fields_are_edited_with_doc_contract(new_trade, api, mail_world):
    """The contract terms card shows every contract field and editField with doc "contract" changes one."""
    # Client.
    client, _ = api
    # Step 1 done.
    approve_step_1(client, new_trade)
    # Contract arrives.
    mail_world["drop"]("Sales contract ALPHA-520-77 / TST-TC-001", SC_BODY)
    # Read it.
    mail_world["intake"].poll()
    # Trade screen.
    detail = client.get(f"/api/trades/{new_trade.pk}").json()
    # Contract received and its terms shown.
    assert (detail["contractStatus"], "arbitration" in {f["key"] for f in detail["contractFields"]}) == (
        "received",
        True,
    )
    # Edit one term.
    edit = {"type": "editField", "doc": "contract", "key": "arbitration", "value": "FOSFA 54"}
    # Accepted.
    assert act(client, new_trade, edit).status_code == 200
    # New value shown.
    assert field(client, new_trade, "arbitration", "contractFields")["value"] == "FOSFA 54"
    # Both documents listed.
    kinds = {d["kind"] for d in client.get(f"/api/trades/{new_trade.pk}").json()["documents"]}
    # TC and contract.
    assert kinds == {"trade_confirmation", "sales_contract"}


def test_list_shows_tc_values_before_approval(api, new_trade):
    """Before Step 1 is approved, the trade list shows the TC values read, not empty columns."""
    # The trade in the list.
    row = next(item for item in api[0].get("/api/trades").json() if item["id"] == str(new_trade.pk))
    # Read values, not zero; received is the email's date.
    assert row["qty"] > 0 and row["commodity"] and row["received"] == row["receivedAt"][:10]
