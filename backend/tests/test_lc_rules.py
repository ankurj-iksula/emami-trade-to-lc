"""Module: tests / LC pack rules the owner accepted.
Failed sends, holds and cancelled drafts, contract clauses, SWIFT codes, shipment terms, load port, FEMA
values, stamp paper, missing PDFs, hidden costs, insurance value, LC number and currency. Every value here
is made up for testing.
Scope: SOW step 5; BRD S5-A02..S5-A09, S5-F08..S5-F19, S5-D07, S5-M05, S5-W12, S6-A06; defaults Q12, Q13,
       Q-S5-A02-1, Q-S5-A04-1, Q-S5-A05-2, Q-S5-D07-1, Q-S5-F08-1, Q-S5-F10-1, Q-S5-F11-1, Q-S5-F14-1,
       Q-S5-F16-1, Q-S5-F17-1, Q-S5-F19-1, Q-S5-M05-1, Q-S5-W12-1, Q-S6-A06-1
"""

import io
import runpy
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from docx import Document

from apps.core.errors import UpstreamFailed
from apps.core.roles import Role
from apps.lc import drafts, generate
from apps.lc.models import LCApplication
from apps.mailbox import outbound
from apps.masters.models import Bank, BankTemplate
from apps.trades.models import Stage, Trade
from tests.helpers import client_for, contract_of
from tests.test_step_5 import (  # noqa: F401 - fixtures used by name
    act,
    complete,
    docx_bytes,
    done,
    pack,
    world,
)

# What a failed send tells the user.
FAILED = "The mailbox could not send the email."


def refuse_mail(_client, _mail) -> None:
    """Purpose:  A mail client that cannot send.
    Inputs:   _client, _mail - unused.
    Output:   never returns.
    Errors:   UpstreamFailed always, as the Graph adapter raises it.
    Security: none.
    Scope:    tooling
    """
    # Typed error.
    raise UpstreamFailed(code="GRAPH_SEND_FAILED", message=FAILED)


def detail(world, user=None) -> dict:  # noqa: F811 - plain argument
    """Purpose:  The first bank's pack as a user sees it on the trade screen.
    Inputs:   world - the Step 5 world; user - who looks, or the preparer.
    Output:   the Pack dict.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One GET.
    answer = client_for(user or world["users"][0]).get(f"/api/trades/{world['trade'].pk}")
    # First bank's pack.
    return pack(answer, world["banks"][0])


def field(shown: dict, key: str) -> dict:
    """Purpose:  One LC field of a pack.
    Inputs:   shown - the Pack dict; key - the field key.
    Output:   the SwiftField dict.
    Errors:   StopIteration when the pack has no such field.
    Security: test data only.
    Scope:    tooling
    """
    # By key.
    return next(item for item in shown["swift"] if item["key"] == key)


def send(world, body: dict):  # noqa: F811 - plain argument
    """Purpose:  Send one command of the preparer about the first bank.
    Inputs:   world - the Step 5 world; body - the command without its bank.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One command.
    return act(world["users"][0], world["trade"], {"bank": str(world["banks"][0].pk)} | body)


def approved(world) -> None:  # noqa: F811 - plain argument
    """Purpose:  Take the first bank's pack to approved.
    Inputs:   world - the Step 5 world.
    Output:   none.
    Errors:   AssertionError when a command is refused.
    Security: test data only.
    Scope:    tooling
    """
    # Preparer and approver.
    preparer, approver = world["users"]
    # Drafts.
    done(preparer, world["trade"], {"type": "createLc"})
    # Filled, generated and submitted.
    complete(preparer, world["trade"], world["banks"][0])
    # Second user.
    done(approver, world["trade"], {"type": "approvePack", "bank": str(world["banks"][0].pk)})


def test_failed_send_gives_the_pack_back(world, monkeypatch, django_capture_on_commit_callbacks):  # noqa: F811
    """A pack whose email fails is approved again with the reason, and can be sent again (Q13)."""
    # Approved pack.
    approved(world)
    # Its policy copy is a row without a stored file, so it stays out of this email.
    LCApplication.objects.update(policy_ref="")
    # The job runs as soon as the command is saved, as with Q_SYNC.
    monkeypatch.setattr(outbound, "async_task", lambda _name, pk: outbound.send_job(pk))
    # The mailbox is down.
    monkeypatch.setattr(outbound, "mail_client", type("Mail", (), {"send": refuse_mail}))
    # The email the user sends.
    email = {"to": world["banks"][0].rfq_email, "cc": "", "subject": "LC application", "body": "Please open."}
    # Sent, and failed.
    with django_capture_on_commit_callbacks(execute=True):
        # Accepted by the command.
        assert send(world, {"type": "emailPack", "email": email}).status_code == 200
    # What the screen shows.
    shown = detail(world)
    # Approved, with the reason and no send date.
    assert (shown["state"], shown["sendFailure"], shown["sentAt"]) == ("approved", FAILED, None)
    # The mailbox is back.
    monkeypatch.setattr(outbound, "mail_client", type("Mail", (), {"send": lambda _client, _mail: None}))
    # Sent again.
    with django_capture_on_commit_callbacks(execute=True):
        # Accepted.
        assert send(world, {"type": "emailPack", "email": email}).status_code == 200
    # What the screen shows now.
    shown = detail(world)
    # Sent, with no old failure.
    assert (shown["state"], shown["sendFailure"]) == ("sent", None)


def test_hold_is_a_flag_and_the_register_lists_it(world):  # noqa: F811 - fixture
    """On hold and cancelled are flags beside the status Draft, also in the LC register (Q13, Q-S5-W12-1)."""
    # Preparer and trade.
    user, trade = world["users"][0], world["trade"]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # An earlier step was reopened.
    drafts.reopened(trade, user)
    # Pack on hold.
    shown = detail(world)
    # A draft with a flag.
    assert (shown["state"], shown["onHold"], shown["cancelled"]) == ("draft", True, False)
    # Made again: two cancelled, two new.
    done(user, trade, {"type": "remakeLc", "reason": "Split changed"})
    # The register.
    rows = client_for(user).get("/api/lcs").json()
    # Cancelled ones are listed as drafts with their flag.
    assert sorted((row["status"], row["onHold"], row["cancelled"]) for row in rows) == [
        ("Draft", False, False),
        ("Draft", False, False),
        ("Draft", False, True),
        ("Draft", False, True),
    ]


def test_cancel_draft_keeps_it_and_frees_the_bank(world):  # noqa: F811 - fixture
    """cancelDraft needs a reason, keeps the draft, and the bank can get a new one (Q-S5-A02-1)."""
    # Preparer and trade.
    user, trade = world["users"][0], world["trade"]
    # Drafts.
    done(user, trade, {"type": "createLc"})
    # The first bank's draft.
    old = detail(world)["id"]
    # A reason is needed.
    assert act(user, trade, {"type": "cancelDraft", "lc": old, "reason": " "}).status_code == 422
    # Cancelled.
    done(user, trade, {"type": "cancelDraft", "lc": old, "reason": "Wrong bank text"})
    # The stored draft.
    app = LCApplication.objects.get(pk=old)
    # Kept, with its reason and its values.
    assert (app.status, app.cancel_reason, app.values["contractNo"]) == (
        "cancelled",
        "Wrong bank text",
        "SC-T-1",
    )
    # Twice is refused.
    assert act(user, trade, {"type": "cancelDraft", "lc": old, "reason": "Again"}).status_code == 409
    # Only the freed bank gets a new draft.
    packs = done(user, trade, {"type": "createLc"})["packs"]
    # One more than before.
    assert len(packs) == 3 and sum(item["cancelled"] for item in packs) == 1


def test_approved_pack_and_foreign_draft_cannot_be_cancelled(world):  # noqa: F811 - fixture
    """An approved pack is not a draft any more, and a draft of another trade is not found."""
    # Approved pack.
    approved(world)
    # Its id.
    body = {"type": "cancelDraft", "lc": detail(world)["id"], "reason": "Not needed"}
    # Refused.
    assert act(world["users"][0], world["trade"], body).status_code == 409
    # Another trade at Step 5.
    other = Trade.objects.create(stage=Stage.LC)
    # Not found there.
    assert act(world["users"][0], other, body).status_code == 404


def test_skipped_bank_gets_its_draft_later(world):  # noqa: F811 - fixture
    """A bank left out for missing templates keeps Step 5 open and gets its draft later (Q-S5-A04-1)."""
    # Preparer, trade and second bank.
    user, trade, bank = world["users"][0], world["trade"], world["banks"][1]
    # No templates yet.
    BankTemplate.objects.filter(bank=bank).update(is_active=False)
    # One draft.
    assert len(done(user, trade, {"type": "createLc"})["packs"]) == 1
    # That LC is issued.
    LCApplication.objects.update(status="issued")
    # Step 5 still waits for the other bank, by name.
    assert drafts.ready(trade) == [f"These banks have no LC draft yet: {bank}."]
    # Templates added.
    BankTemplate.objects.filter(bank=bank).update(is_active=True)
    # The missing draft is made.
    assert len(done(user, trade, {"type": "createLc"})["packs"]) == 2


def test_contract_clause_text_stands_beside_the_field(world):  # noqa: F811 - fixture
    """46A, 47A, 48, 71B and 78 each carry the contract's own clause, null when absent (Q-S5-A05-2)."""
    # Contract reading with two clauses.
    contract_of(
        world["trade"], {"clause.documents": "Full set of bills of lading", "clause.charges": "For buyer"}
    )
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # The pack.
    shown = detail(world)
    # Contract text per field.
    texts = {
        key: field(shown, key)["contractText"]
        for key in ("documents", "conditions", "presentation", "charges", "instructions", "goods")
    }
    # Present ones as written, the others null.
    assert texts == {
        "documents": "Full set of bills of lading",
        "conditions": None,
        "presentation": None,
        "charges": "For buyer",
        "instructions": None,
        "goods": None,
    }


def test_swift_code_of_a_named_bank(world):  # noqa: F811 - fixture
    """The nominated bank's code comes from the Bank Master; a typed one is flagged (Q-S5-F08-1)."""
    # A bank in the master and its trade contract.
    Bank.objects.create(name="Delta Trust", swift_code="DELTAXX1")
    # Nominated with more words around its name.
    contract_of(world["trade"], {"advisingBank": "Delta Trust, Main Street"})
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # The codes of the issuing and the advising bank.
    shown = detail(world)
    # Both from the master, not flagged.
    assert [
        (field(shown, key)["value"], field(shown, key)["flag"]) for key in ("bankSwift", "advisingSwift")
    ] == [
        ("TESTXX22", None),
        ("DELTAXX1", None),
    ]
    # Another bank, not in the master.
    assert send(world, {"type": "editSwift", "key": "advisingBank", "value": "Omega Bank"}).status_code == 200
    # No code is guessed; the pack needs one.
    empty = field(detail(world), "advisingSwift")
    # Empty, required and flagged.
    assert (empty["value"], empty["required"], bool(empty["flag"])) == ("", True, True)
    # A code of the wrong form.
    assert send(world, {"type": "editSwift", "key": "advisingSwift", "value": "OMEGA"}).status_code == 422
    # A code typed on the draft.
    assert send(world, {"type": "editSwift", "key": "advisingSwift", "value": "omegxx22"}).status_code == 200
    # What the approver sees.
    typed = field(detail(world, world["users"][1]), "advisingSwift")
    # In capitals, with the flag.
    assert typed["value"] == "OMEGXX22" and typed["flag"].startswith("Check this")


def test_reimbursing_bank_needs_its_code_only_when_named(world):  # noqa: F811 - fixture
    """53D has no required code until a reimbursing bank is typed; a bank in the master brings its code."""
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # No reimbursing bank.
    assert field(detail(world), "reimbursingSwift")["required"] is False
    # The second bank reimburses.
    assert send(world, {"type": "editSwift", "key": "reimbursing", "value": "Beta"}).status_code == 200
    # Its code.
    code = field(detail(world), "reimbursingSwift")
    # From the master.
    assert (code["value"], code["required"]) == ("TESTXX22", True)


def test_shipment_terms_come_from_the_contract_only(world):  # noqa: F811 - fixture
    """44C, parity and the extension clause stay empty and flagged without the contract's own text."""
    # The trade holds values of the Trade Confirmation.
    Trade.objects.filter(pk=world["trade"].pk).update(basis="FOB")
    # A contract that states none of the three.
    contract_of(world["trade"], {"contractNo": "SC-T-1"})
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # The pack.
    shown = detail(world)
    # Each of the three.
    for key in ("latestShipment", "parity", "extensionClause"):
        # Empty, required and flagged.
        assert (field(shown, key)["value"], field(shown, key)["required"]) == ("", True)
        # Says why.
        assert "contract does not state this" in field(shown, key)["flag"]
    # Nothing of the confirmation in the goods text.
    assert "FOB" not in field(shown, "goods")["value"]
    # Submission names them.
    assert any("44C Latest shipment date" in reason for reason in shown["problems"])


def test_shipment_terms_stated_by_the_contract(world):  # noqa: F811 - fixture
    """The last day of the contract's period fills 44C; parity and the clause are shown as written."""
    # A contract that states all three.
    contract_of(
        world["trade"],
        {
            "latestShipment": "1-15 February 2026",
            "parity": "CNF",
            "extensionClause": "Eight days at load port",
        },
    )
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # The pack.
    shown = detail(world)
    # Contract values, not the confirmation's 31 January.
    assert [field(shown, key)["value"] for key in ("latestShipment", "parity", "extensionClause")] == [
        "2026-02-15",
        "CNF",
        "Eight days at load port",
    ]


def test_load_port_takes_the_contract_origin(world):  # noqa: F811 - fixture
    """With no load port in the contract, 44E holds the contract's origin text as written (Q-S5-F14-1)."""
    # Origin only.
    contract_of(world["trade"], {"origin": "Any origin except Testland"})
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # Not the trade's Port A.
    assert field(detail(world), "loadPort")["value"] == "Any origin except Testland"


def test_fema_form_values_are_asked_stored_and_printed(world):  # noqa: F811 - fixture
    """A value the bank's FEMA form asks for waits for the user, then is printed (Q-S5-F17-1)."""
    # A FEMA form with one open value.
    BankTemplate.objects.create(
        bank=world["banks"][0],
        document_name="FEMA declaration",
        template_file=ContentFile(docx_bytes("Purpose: {{ fema_purpose_code }}"), "fema.docx"),
        sequence=5,
    )
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # Generated.
    send(world, {"type": "generatePack"})
    # The pack.
    shown = detail(world)
    # Asked for, and named as a problem.
    assert shown["declarations"]["femaValues"] == {"purpose_code": ""}
    # In plain words.
    assert "Enter the values the FEMA form asks for: purpose code." in shown["problems"]
    # A bad name is refused.
    bad = {"type": "setDeclaration", "key": "femaValues", "value": {"purpose code!": "P1"}}
    # Wrong form.
    assert send(world, bad).status_code == 422
    # Typed by the user.
    assert send(world, bad | {"value": {"purpose_code": "P1"}}).status_code == 200
    # Generated again.
    send(world, {"type": "generatePack"})
    # The FEMA form.
    row = next(doc for doc in detail(world)["docs"] if doc["name"] == "FEMA declaration")
    # Its Word file.
    served = client_for(world["users"][0]).get(f"/api/files/{row['wordFileId']}")
    # Printed.
    assert Document(io.BytesIO(served.content)).paragraphs[0].text == "Purpose: P1"


def stamp_row(world) -> dict:  # noqa: F811 - plain argument
    """Purpose:  The one stamp paper line of the first bank's pack.
    Inputs:   world - the Step 5 world.
    Output:   the PackDoc dict.
    Errors:   ValueError when there is not exactly one.
    Security: test data only.
    Scope:    tooling
    """
    # Exactly one line.
    (row,) = (doc for doc in detail(world)["docs"] if doc["kind"] == "stamp")
    # That line.
    return row


def test_stamp_paper_is_listed_for_the_user_to_arrange(world):  # noqa: F811 - fixture
    """Without a stamp paper template the pack lists the item with no file; with one it does not."""
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # The listed item.
    row = stamp_row(world)
    # By hand, no file.
    assert (row["name"], row["state"], row["wordFileId"]) == ("Stamp paper", "byHand", None)
    # It stops nothing.
    assert "tamp" not in " ".join(detail(world)["problems"])
    # The bank adds its own text.
    BankTemplate.objects.create(
        bank=world["banks"][0],
        document_name="Stamp paper text",
        kind="stamp",
        template_file=ContentFile(docx_bytes("Text"), "s.docx"),
    )
    # That template is listed now, waiting to be generated.
    assert (stamp_row(world)["name"], stamp_row(world)["state"]) == ("Stamp paper text", "missing")


def failing_pdf(_content: bytes, _name: str) -> bytes:
    """Purpose:  A PDF service that fails.
    Inputs:   _content, _name - unused.
    Output:   never returns.
    Errors:   UpstreamFailed always.
    Security: none.
    Scope:    tooling
    """
    # As the documents engine raises it.
    raise UpstreamFailed(code="PDF_CONVERT_FAILED", message="The PDF could not be made. Try again.")


@pytest.mark.parametrize("service", [lambda _content, _name: None, failing_pdf], ids=["not set", "fails"])
def test_missing_pdf_blocks_the_pack(world, settings, monkeypatch, service):  # noqa: F811 - fixture
    """Without a PDF the Word file is kept, the gap is flagged and the pack cannot go on (Q-S5-M05-1)."""
    # The production rule.
    settings.LC_WORD_ONLY = False
    # No PDF.
    monkeypatch.setattr(generate, "to_pdf", service)
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # Generated all the same.
    assert send(world, {"type": "generatePack"}).status_code == 200
    # The pack.
    shown = detail(world)
    # Word file there, PDF flagged.
    assert shown["docs"][0]["wordFileId"] and shown["docs"][0]["pdfMissing"] is True
    # Submission names the document.
    assert any("The PDF is missing for: LC application form" in reason for reason in shown["problems"])
    # The service works again.
    monkeypatch.setattr(generate, "to_pdf", lambda _content, _name: b"%PDF-1.4")
    # Generated again.
    send(world, {"type": "generatePack"})
    # The pack now.
    shown = detail(world)
    # Nothing missing.
    assert shown["docs"][0]["pdfMissing"] is False
    # No reason left about it.
    assert not any("PDF" in reason for reason in shown["problems"])


@pytest.mark.parametrize(("debug", "allowed"), [("true", True), ("false", False)])
def test_word_only_is_never_on_in_production(monkeypatch, debug, allowed):
    """LC_WORD_ONLY counts only with DEBUG, whatever the environment says."""
    # Asked for in both cases.
    monkeypatch.setenv("LC_WORD_ONLY", "true")
    # Developer machine or production.
    monkeypatch.setenv("DJANGO_DEBUG", debug)
    # The settings file as the server reads it.
    loaded = runpy.run_path(str(Path(__file__).parents[1] / "config" / "settings.py"))
    # On only with DEBUG.
    assert loaded["LC_WORD_ONLY"] is allowed


def test_costs_of_a_pack_are_hidden_from_the_trade_team(world, make_user):  # noqa: F811 - fixture
    """Funding code and confirmation cost reach financing viewers only (Q-S6-A06-1)."""
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # A confirmation cost on every draft.
    LCApplication.objects.update(confirmation_pct="0.45")
    # Trade team, then Audit.
    seen = [detail(world, user) for user in (world["users"][0], make_user(Role.AUDIT))]
    # Hidden, then shown.
    assert [(item["fundingCode"], item["confPct"]) for item in seen] == [(None, None), ("FC1", 0.45)]


@pytest.mark.parametrize("value", [0, "0.00", -5])
def test_insurance_value_must_be_above_zero(world, value):  # noqa: F811 - fixture
    """An insurance value of 0 is refused (Q-S5-F19-1)."""
    # Drafts.
    done(world["users"][0], world["trade"], {"type": "createLc"})
    # Typed value.
    answer = send(world, {"type": "setDeclaration", "key": "insuranceValue", "value": value})
    # Refused.
    assert answer.status_code == 422 and "above zero" in answer.json()["detail"]


@pytest.mark.parametrize(
    ("number", "status"),
    [("LC.1", 200), ("ab/12-3.4", 200), ("L" * 24, 200), ("LC1", 422), ("L" * 25, 422), ("LC 1234", 422)],
)
def test_lc_number_rule(world, number, status):  # noqa: F811 - fixture
    """4 to 24 letters, digits, slashes, hyphens and dots (Q12)."""
    # Approved pack.
    approved(world)
    # Recorded.
    answer = send(world, {"type": "recordLc", "lcNo": number, "issuedOn": "2025-12-01"})
    # Accepted or refused.
    assert answer.status_code == status


@pytest.mark.parametrize(
    ("price", "words"),
    [
        ("1,174.00 per MT", "names no currency the system knows"),
        ("XYZ 1,174.00 per MT", "names no currency the system knows"),
        ("THB 41,500 per MT", "priced in THB"),
        ("USD 1,174.00 per MT", None),
    ],
)
def test_lc_needs_a_known_usd_price(world, price, words):  # noqa: F811 - fixture
    """A contract price with no, an unknown or another currency blocks the LC (Q-S5-F10-1)."""
    # The contract's price as written.
    contract_of(world["trade"], {"price": price})
    # Create.
    answer = act(world["users"][0], world["trade"], {"type": "createLc"})
    # Made, or refused with the reason.
    assert answer.status_code == (409 if words else 200)
    # Plain words.
    assert words is None or words in answer.json()["detail"]
