"""Module: tests / Step 5 LC preparation through the API.
A trade at Step 5 with two released LC lines has one draft per line; locked fields stay locked; the
pack is generated from a Word template, submitted, approved by a second user, given to the bank and its
LC recorded; the last LC closes the trade. Every value is made up for these tests.
Scope: SOW step 5; BRD S5-A02, S5-A03, S5-A06, S5-A08, S5-A09, S5-X04; decisions D32, D36; default Q10
"""

import io
from datetime import date
from decimal import Decimal

import pytest
from django.core.files.base import ContentFile
from django.utils import timezone
from docx import Document

from apps.core.roles import Role
from apps.financing.models import FundingQuote
from apps.lc.models import LCApplication
from apps.mailbox.models import Attachment, OutboundEmail
from apps.masters.models import AppSetting, Bank, BankTemplate, Supplier
from apps.plan.models import LCLine
from apps.trades.models import Stage, Trade
from apps.vessels.models import VesselNomination
from tests.helpers import client_for
from tests.line_helpers import released_line

# Placeholder line of the test template.
TEMPLATE_TEXT = "LC for {{ contractNo }}: {{ amount }} ({{ amountWords }}) on {{ vesselName }}"


def docx_bytes(text: str) -> bytes:
    """Make a one-line Word file."""
    # New document.
    document = Document()
    # One paragraph.
    document.add_paragraph(text)
    # Into memory.
    out = io.BytesIO()
    # Save it.
    document.save(out)
    # Bytes.
    return out.getvalue()


def make_bank(name: str, with_template: bool = True) -> Bank:
    """A Bank Master row with an address and, when asked, one template."""
    # Bank row.
    bank = Bank.objects.create(name=name, swift_code="TESTXX22", rfq_email=f"lc@{name.lower()}.example")
    # Its Word template.
    if with_template:
        # One document in the set.
        BankTemplate.objects.create(
            bank=bank,
            document_name="LC application form",
            template_file=ContentFile(docx_bytes(TEMPLATE_TEXT), "f.docx"),
        )
    # The bank.
    return bank


def make_trade() -> Trade:
    """A trade at Step 5 for 2,000 MT at USD 1,174 per MT, with a supplier that has 46A and 47A lists."""
    # Supplier with a documents list and a conditions list.
    supplier = Supplier.objects.create(
        name="Test Seller SA", documents_46a="Invoice", conditions_47a="Charges outside"
    )
    # The trade.
    return Trade.objects.create(
        stage=Stage.LC, supplier=supplier, seller_name="Test Seller SA", contract_reference="SC-T-1",
        commodity="Test oil", quantity_mt=Decimal("2000"), price_per_mt=Decimal("1174"), tolerance="+/- 2%",
        load_port="Port A", discharge_port="Port B", shipment_to=date(2026, 1, 31),
    )  # fmt: skip


@pytest.fixture
def world(db, tmp_path, settings, make_user):
    """A trade at Step 5 with one released LC line of 1,000 MT at each of two banks."""
    # Files under the temp folder, no PDF converter.
    settings.MEDIA_ROOT, settings.GOTENBERG_URL = tmp_path, ""
    # Applicant setting.
    AppSetting.objects.update_or_create(key="lc_applicant", defaults={"value": "Test Buyer Ltd"})
    # The trade.
    trade = make_trade()
    # Its vessel.
    VesselNomination.objects.create(
        trade=trade, vessel_name="MT TEST", imo_number="1234567", status="approved"
    )
    # Two banks.
    banks = [make_bank("Alpha"), make_bank("Beta")]
    # Finance releases the lines.
    finance = make_user(Role.FINANCE)
    # 1,000 MT each, with a draft.
    lines = [released_line(trade, bank, finance) for bank in banks]
    # Step 4 is done; it was open while only one line was there.
    Trade.objects.filter(pk=trade.pk).update(stage=Stage.LC)
    # As stored.
    trade.refresh_from_db()
    # Two Trade users.
    users = [make_user(Role.TRADE) for _ in range(2)]
    # Everything the tests need.
    return {"trade": trade, "banks": banks, "lines": lines, "users": users, "finance": finance}


def named(trade, body: dict) -> dict:
    """A command with the LC line of the bank it names."""
    # Commands name the line; the tests name its bank.
    line = LCLine.objects.filter(trade=trade, bank_id=body.get("bank", 0), removed=False).first()
    # The line's id, if there is one.
    return body | ({"line": str(line.pk)} if line else {})


def act(user, trade, body: dict):
    """Send one command as a user."""
    # One POST.
    return client_for(user).post(f"/api/trades/{trade.pk}/actions", named(trade, body), format="json")


def pack(response, bank) -> dict:
    """The pack of a bank in a TradeDetail answer."""
    # By bank id.
    return next(item for item in response.json()["packs"] if item["bank"] == str(bank.pk))


def done(user, trade, body: dict) -> dict:
    """Send one command that must succeed; return the TradeDetail."""
    # One POST.
    response = act(user, trade, body)
    # Succeeded, or show why not.
    assert response.status_code == 200, response.json()
    # The answer.
    return response.json()


def fill_fields(user, trade, bank) -> None:
    """Type made-up text into every empty required field the user may type."""
    # Current pack.
    current = pack(client_for(user).get(f"/api/trades/{trade.pk}"), bank)
    # Empty required fields; the expiry date is a declaration.
    keys = [f["key"] for f in current["swift"] if f["required"] and not f["value"]]
    # Type each.
    for key in set(keys) - {"expiry"}:
        # Made-up text.
        done(user, trade, {"type": "editSwift", "bank": str(bank.pk), "key": key, "value": "Test"})


def complete(user, trade, bank) -> None:
    """Fill every empty required field and declaration, then generate and submit the pack."""
    # Fields first.
    fill_fields(user, trade, bank)
    # A stored policy copy of this trade.
    policy = Attachment.objects.create(filename="policy.pdf", blob_path="x", sha256="0", trade=trade)
    # Declarations, then the policy.
    values = {"fema": True, "ogl": "OGL", "insuranceValue": 1300000, "expiry": "2026-03-31"}
    # Each one.
    for key, value in [*values.items(), ("policyFileId", f"att-{policy.pk}")]:
        # Set it.
        done(user, trade, {"type": "setDeclaration", "bank": str(bank.pk), "key": key, "value": value})
    # Generate, then submit.
    for kind in ("generatePack", "submitPack"):
        # Each step.
        done(user, trade, {"type": kind, "bank": str(bank.pk)})


def issue(preparer, approver, trade, bank) -> None:
    """Take a prepared pack through four-eyes approval, the day it went to the bank and its LC number."""
    # The preparer cannot approve (Q10).
    assert act(preparer, trade, {"type": "approvePack", "bank": str(bank.pk)}).status_code == 409
    # A second user can.
    done(approver, trade, {"type": "approvePack", "bank": str(bank.pk)})
    # Signed and given to the bank today.
    today = timezone.localdate().isoformat()
    # Recorded.
    done(preparer, trade, {"type": "giveToBank", "bank": str(bank.pk), "date": today})
    # LC number.
    done(
        preparer,
        trade,
        {"type": "recordLc", "bank": str(bank.pk), "lcNo": f"LCTEST{bank.pk}", "issuedOn": today},
    )


def test_each_line_has_one_draft(world):
    """Each LC line has its draft by itself, with the locked values of the line and its quote."""
    # The trade screen.
    response = client_for(world["users"][0]).get(f"/api/trades/{world['trade'].pk}")
    # Two drafts.
    assert len(response.json()["packs"]) == 2
    # First bank's values.
    first = pack(response, world["banks"][0])
    # 1,000 MT x 1,174 and the tenor; the trade team does not see the funding code (Q-S6-A06-1).
    assert (first["amount"], first["fundingCode"], first["tenorDays"]) == (1174000.0, None, 180)
    # Kept on the draft all the same.
    assert LCApplication.objects.get(pk=first["id"]).funding_code == "FC1"
    # Words match figures.
    assert first["amountWords"] == "USD One Million One Hundred Seventy Four Thousand Only"
    # Nothing keeps its documents back.
    assert first["blocks"] == []


def test_bank_without_templates_makes_no_documents(world):
    """Default Q-S5-A04-1: the draft says what is missing, and its documents cannot be made."""
    # Second bank loses its templates.
    BankTemplate.objects.filter(bank=world["banks"][1]).delete()
    # Generate.
    response = act(
        world["users"][0], world["trade"], {"type": "generatePack", "bank": str(world["banks"][1].pk)}
    )
    # Refused with the reason.
    assert response.status_code == 409 and "no document templates" in response.json()["detail"]


def test_no_documents_without_the_go_ahead(world):
    """No final documents before finance releases the line (D34)."""
    # Not released.
    FundingQuote.objects.update(go_ahead_at=None)
    # Generate.
    response = act(
        world["users"][0], world["trade"], {"type": "generatePack", "bank": str(world["banks"][0].pk)}
    )
    # Refused with the reason.
    assert response.status_code == 409 and "go-ahead" in response.json()["detail"]


def test_locked_field_is_refused_and_edit_restores(world):
    """Default Q-S5-A08-1: 32B is locked; a free field changes and an empty value restores it."""
    # Bank id.
    bank = str(world["banks"][0].pk)
    # Locked amount.
    assert (
        act(
            world["users"][0],
            world["trade"],
            {"type": "editSwift", "bank": bank, "key": "amount", "value": "1"},
        ).status_code
        == 409
    )
    # Free field.
    edited = act(
        world["users"][0],
        world["trade"],
        {"type": "editSwift", "bank": bank, "key": "goods", "value": "New text"},
    )
    # Kept as an edit.
    assert pack(edited, world["banks"][0])["edits"] == {"goods": "New text"}
    # Restore.
    restored = act(
        world["users"][0], world["trade"], {"type": "editSwift", "bank": bank, "key": "goods", "value": ""}
    )
    # No edit left.
    assert pack(restored, world["banks"][0])["edits"] == {}


def test_generate_stores_the_filled_document(world):
    """The bank's template is filled and served under its lcd id."""
    # Generate.
    response = act(
        world["users"][0], world["trade"], {"type": "generatePack", "bank": str(world["banks"][0].pk)}
    )
    # Word file id.
    file_id = pack(response, world["banks"][0])["docs"][0]["wordFileId"]
    # Served to a trade viewer.
    served = client_for(world["users"][1]).get(f"/api/files/{file_id}")
    # Filled text.
    text = Document(io.BytesIO(served.content)).paragraphs[0].text
    # Contract number, amount and vessel are in it.
    assert served.status_code == 200 and "SC-T-1" in text and "1,174,000.00" in text and "MT TEST" in text


def test_submit_names_what_is_missing(world):
    """S5-A09: an incomplete draft is not submitted."""
    # Submit at once.
    response = act(
        world["users"][0], world["trade"], {"type": "submitPack", "bank": str(world["banks"][0].pk)}
    )
    # Refused with the reasons.
    assert response.status_code == 409 and "Set the OGL status." in response.json()["detail"]


def test_full_flow_closes_the_trade(world):
    """Q10 four eyes, given to the bank, LC numbers, register, trade completed."""
    # Preparer and approver.
    preparer, approver = world["users"]
    # Each bank.
    for bank in world["banks"]:
        # Prepared and submitted.
        complete(preparer, world["trade"], bank)
        # Approved, given and issued.
        issue(preparer, approver, world["trade"], bank)
    # Nothing was emailed to a bank by itself (D34).
    assert not OutboundEmail.objects.filter(purpose="lc_pack").exists()
    # The trade is completed.
    world["trade"].refresh_from_db()
    # Stage.
    assert world["trade"].stage == Stage.COMPLETED
    # Register.
    rows = client_for(preparer).get("/api/lcs").json()
    # Both LCs issued.
    assert sorted(row["status"] for row in rows) == ["Issued", "Issued"]
    # Numbers kept.
    assert {row["no"] for row in rows} == {f"LCTEST{bank.pk}" for bank in world["banks"]}


def test_wrong_role_is_refused(world, make_user):
    """Treasury can view the LC area but not change it; Audit can view the register."""
    # Treasury user.
    treasury = make_user(Role.TREASURY)
    # Command refused.
    assert (
        act(treasury, world["trade"], {"type": "generatePack", "bank": str(world["banks"][0].pk)}).status_code
        == 403
    )
    # Register shown.
    assert client_for(treasury).get("/api/lcs").status_code == 200
    # Audit views it.
    assert client_for(make_user(Role.AUDIT)).get("/api/lcs").status_code == 200


def test_policy_copy_of_another_trade_is_refused(world):
    """A policy copy stored for a different trade cannot be attached to this trade's pack."""
    # A file of another trade.
    other = Attachment.objects.create(
        filename="p.pdf", blob_path="x", sha256="0", trade=Trade.objects.create(stage=Stage.LC)
    )
    # Attach it.
    body = {"type": "setDeclaration", "bank": str(world["banks"][0].pk), "key": "policyFileId"}
    # Same answer as a missing file.
    assert act(world["users"][0], world["trade"], body | {"value": f"att-{other.pk}"}).status_code == 404


def test_pack_export_is_one_drafts_fields(world):
    """POST /exports/pack gives one draft's MT 700 fields; an unknown bank is 404."""
    # Export filters of the first bank.
    body = {"filters": {"trade": str(world["trade"].pk), "bank": str(world["banks"][0].pk)}}
    # Export.
    answer = client_for(world["users"][0]).post("/api/exports/pack", body, format="json")
    # Stored file.
    assert answer.status_code in (200, 201) and "/api/files/rep-" in answer.json()["url"]
    # Unknown bank.
    body["filters"]["bank"] = "999999"
    # Not found.
    assert client_for(world["users"][0]).post("/api/exports/pack", body, format="json").status_code == 404


def test_pack_editor_cannot_approve(world, make_user):
    """A user who changed a pack field cannot approve the pack; an untouched user can."""
    # Preparer, editor and approver.
    preparer, editor = world["users"]
    # Third user.
    approver = make_user(Role.TRADE)
    # Trade and first bank.
    trade, bank = world["trade"], world["banks"][0]
    # The editor changes one field.
    key = next(
        f["key"]
        for f in pack(client_for(editor).get(f"/api/trades/{trade.pk}"), bank)["swift"]
        if not f["locked"]
    )
    # Changed.
    done(editor, trade, {"type": "editSwift", "bank": str(bank.pk), "key": key, "value": "Changed"})
    # The preparer completes and submits.
    complete(preparer, trade, bank)
    # The editor is refused.
    assert act(editor, trade, {"type": "approvePack", "bank": str(bank.pk)}).json()["code"] == "SAME_USER"
    # The third user approves.
    done(approver, trade, {"type": "approvePack", "bank": str(bank.pk)})
