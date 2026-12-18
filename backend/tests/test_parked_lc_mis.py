"""Module: tests / supplier 46A and 47A lists, bank text, pack sender, MIS LC dates and measures export.
Fields 46A and 47A come from the supplier's two lists and a supplier with no 46A documents blocks
createLc; the bank's own text fills 48, 71B and 78, and blank text leaves them as before; the master
saves accept and return the new keys; the pack shows who sent it and when; the MIS rows carry the
first LC submitted and sent times; the measures card exports to Excel. Every value is made up.
Scope: SOW step 5 (Supplier Master, Bank Master, emailPack), step 6 (MIS, Excel export)
"""

import importlib
import io
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps as django_apps
from django.utils import timezone
from openpyxl import load_workbook

from apps.core.roles import Role
from apps.financing.models import BankAllocation, BankQuote, FinancingRequest
from apps.lc.models import LCApplication
from apps.masters.models import AppSetting, Bank, Supplier
from apps.trades.models import ReviewStatus, TradeConfirmation
from apps.vessels.models import VesselNomination
from tests.helpers import client_for
from tests.test_step_5 import act, complete, done, make_bank, make_trade, pack

# India time, as the screens show it.
INDIA = ZoneInfo("Asia/Kolkata")
# Made-up wording of a test bank for fields 48, 71B and 78.
BANK_TEXT = {
    "presentation": "Documents within 21 days of shipment.",
    "charges": "All charges outside the test bank are for the beneficiary.",
    "instructions": "Test bank reimburses on receipt of complying documents.",
}


@pytest.fixture
def lc_world(db, tmp_path, settings, make_user):
    """A trade at Step 5 with one approved bank line of 2,000 MT and two Trade users."""
    # Files under the temp folder, no PDF converter.
    settings.MEDIA_ROOT, settings.GOTENBERG_URL = tmp_path, ""
    # Applicant setting.
    AppSetting.objects.update_or_create(key="lc_applicant", defaults={"value": "Test Buyer Ltd"})
    # The trade, its supplier lists set by make_trade.
    trade = make_trade()
    # A second document on the 46A list.
    Supplier.objects.filter(pk=trade.supplier_id).update(documents_46a="Invoice\n\n  Certificate of origin  ")
    # Vessel and approved request.
    nomination = VesselNomination.objects.create(trade=trade, vessel_name="MT TEST", imo_number="1234567")
    # Approved by Treasury.
    request = FinancingRequest.objects.create(trade=trade, nomination=nomination, status="approved")
    # One bank with one template.
    bank = make_bank("Gamma")
    # The whole quantity.
    line = BankAllocation.objects.create(request=request, bank=bank, allocated_mt=2000)
    # Its quote.
    BankQuote.objects.create(allocation=line, funding_code="FC-T", tenor_days=90, status="accepted")
    # Two Trade users; the first has a full name.
    users = [make_user(Role.TRADE), make_user(Role.TRADE)]
    # Made-up name.
    users[0].first_name, users[0].last_name = "Asha", "Testperson"
    # Save it.
    users[0].save(update_fields=["first_name", "last_name"])
    # Everything the tests need.
    return {"trade": trade, "bank": bank, "users": users}


def swift_of(detail_pack: dict) -> dict:
    """Field key to value of one pack."""
    # By key.
    return {field["key"]: field["value"] for field in detail_pack["swift"]}


def created(world) -> dict:
    """Run createLc and give the bank's pack."""
    # Create.
    answer = done(world["users"][0], world["trade"], {"type": "createLc"})
    # The one pack.
    return next(item for item in answer["packs"] if item["bank"] == str(world["bank"].pk))


def test_46a_and_47a_come_from_the_two_lists(lc_world):
    """46A takes the documents list and 47A the conditions list, trimmed and without blank lines."""
    # Fields of the new draft.
    values = swift_of(created(lc_world))
    # Each from its own list.
    assert values["documents"] == "Invoice\nCertificate of origin"
    # Conditions only.
    assert values["conditions"] == "Charges outside"


def test_supplier_without_documents_blocks_create_lc(lc_world):
    """Conditions alone are not enough: no 46A documents means no LC draft."""
    # Documents list emptied; conditions kept.
    Supplier.objects.filter(pk=lc_world["trade"].supplier_id).update(documents_46a="")
    # Try.
    answer = act(lc_world["users"][0], lc_world["trade"], {"type": "createLc"})
    # Refused with a plain reason naming 46A.
    assert answer.status_code == 409 and "documents required (46A)" in str(answer.json())
    # Nothing made.
    assert not LCApplication.objects.filter(trade=lc_world["trade"]).exists()


def test_bank_text_fills_48_71b_78(lc_world):
    """The bank's own text fills the three template fields of the draft."""
    # Bank text in the master.
    Bank.objects.filter(pk=lc_world["bank"].pk).update(
        presentation_48=BANK_TEXT["presentation"],
        charges_71b=BANK_TEXT["charges"],
        instructions_78=BANK_TEXT["instructions"],
    )
    # Fields of the new draft.
    values = swift_of(created(lc_world))
    # Each from the bank.
    assert {key: values[key] for key in BANK_TEXT} == BANK_TEXT


def test_blank_bank_text_keeps_todays_behaviour(lc_world):
    """With no bank text the three fields stay empty for the user to fill, as before."""
    # Only the charges are set.
    Bank.objects.filter(pk=lc_world["bank"].pk).update(charges_71b="  ")
    # Draft.
    detail = created(lc_world)
    # Empty, and named as missing.
    assert swift_of(detail)["presentation"] == "" and swift_of(detail)["charges"] == ""
    # Still required before submitting.
    assert any("48 Period for presentation" in problem for problem in detail["problems"])


def test_supplier_writer_accepts_and_returns_the_lists(make_user):
    """A supplier saved with documents and conditions returns them, and clauses as both together."""
    # Finance user (masters change right).
    admin = client_for(make_user(Role.FINANCE))
    # Lines with spaces and a blank one.
    body = {
        "name": "Test Seller Two",
        "documents": [" Invoice ", "", "Packing list"],
        "conditions": ["Late ok"],
    }
    # Save.
    saved = admin.put("/api/masters/suppliers/S-new", body, format="json").json()
    # Trimmed, blank dropped.
    assert (saved["documents"], saved["conditions"]) == (["Invoice", "Packing list"], ["Late ok"])
    # Documents marked 46A, then the conditions.
    assert saved["clauses"] == ["46A: Invoice", "46A: Packing list", "Late ok"]
    # Stored one per line.
    assert Supplier.objects.get(name="Test Seller Two").documents_46a == "Invoice\nPacking list"


def test_supplier_writer_refuses_bad_lists_and_reads_older_clauses(make_user):
    """Too long or non-text lists are 422; a body with only clauses is sorted by its 46A marks."""
    # Finance user.
    admin = client_for(make_user(Role.FINANCE))
    # Not a list.
    assert (
        admin.put("/api/masters/suppliers/S-a", {"name": "A", "documents": "x"}, format="json").status_code
        == 422
    )
    # Over 50 entries.
    many = {"name": "B", "conditions": ["x"] * 51}
    # Refused.
    assert admin.put("/api/masters/suppliers/S-b", many, format="json").status_code == 422
    # Older screen: one clause list.
    body = {"name": "Test Seller Three", "clauses": ["46A: Invoice", "47A: Late ok", "Other term"]}
    # Save.
    saved = admin.put("/api/masters/suppliers/S-c", body, format="json").json()
    # Sorted into the two lists.
    assert (saved["documents"], saved["conditions"]) == (["Invoice"], ["Late ok", "Other term"])


def test_bank_writer_accepts_and_returns_bank_text(make_user):
    """A bank saved with bankText returns it; a later save without it keeps it; bad text is 422."""
    # Finance user.
    admin = client_for(make_user(Role.FINANCE))
    # Save.
    body = {"name": "Test Bank Delta", "bankText": BANK_TEXT}
    # New bank.
    saved = admin.put("/api/masters/banks/B-new", body, format="json").json()
    # Returned.
    assert saved["bankText"] == BANK_TEXT
    # Save again with only one key.
    again = {"name": "Test Bank Delta", "bankText": {"charges": ""}}
    # Charges cleared, the others kept.
    after = admin.put(f"/api/masters/banks/{saved['id']}", again, format="json").json()["bankText"]
    # Checked.
    assert after == BANK_TEXT | {"charges": ""}
    # Not an object.
    assert (
        admin.put("/api/masters/banks/B-x", {"name": "X", "bankText": "x"}, format="json").status_code == 422
    )
    # Too long.
    long_text = {"name": "Y", "bankText": {"presentation": "x" * 2001}}
    # Refused.
    assert admin.put("/api/masters/banks/B-y", long_text, format="json").status_code == 422


def test_copy_migration_moves_clauses_into_46a(db):
    """Existing clause text is copied into the 46A list; a filled 46A list is left alone."""
    # One supplier with old clauses only, one with a 46A list already.
    Supplier.objects.create(name="Test Seller Old", standard_clauses="Invoice\nLate ok")
    # Already moved.
    Supplier.objects.create(name="Test Seller New", standard_clauses="Old", documents_46a="Kept")
    # The migration's step.
    step = importlib.import_module("apps.masters.migrations.0009_copy_clauses_auto").copy_clauses
    # Run it.
    step(django_apps, None)
    # Copied, and left alone.
    assert Supplier.objects.get(name="Test Seller Old").documents_46a == "Invoice\nLate ok"
    # Kept.
    assert Supplier.objects.get(name="Test Seller New").documents_46a == "Kept"


def test_pack_shows_who_sent_it_and_when(lc_world):
    """sentAt and sentBy are null until emailPack, then the sender's name and India time."""
    # Users and bank.
    preparer, approver, bank, trade = *lc_world["users"], lc_world["bank"], lc_world["trade"]
    # Draft, prepared and submitted.
    created(lc_world)
    # Fill, generate, submit.
    complete(preparer, trade, bank)
    # Approved by the second user.
    detail = pack(act(approver, trade, {"type": "approvePack", "bank": str(bank.pk)}), bank)
    # Not sent yet.
    assert (detail["sentAt"], detail["sentBy"]) == (None, None)
    # Email to the bank's address.
    email = {"to": bank.rfq_email, "cc": "", "subject": "LC application", "body": "Please open."}
    # Send.
    answer = done(preparer, trade, {"type": "emailPack", "bank": str(bank.pk), "email": email})
    # The pack now.
    sent = next(item for item in answer["packs"] if item["bank"] == str(bank.pk))
    # Display name of the sender.
    assert sent["sentBy"] == "Asha Testperson"
    # India time to the minute.
    assert sent["sentAt"].endswith("+05:30") and len(sent["sentAt"]) == len("2026-01-01T10:00+05:30")


@pytest.fixture
def mis_world(new_trade, settings, tmp_path):
    """A confirmed trade with two LC drafts, each submitted and sent at made-up times."""
    # Generated files under the temp folder.
    settings.MEDIA_ROOT = tmp_path
    # TC confirmed by a user.
    TradeConfirmation.objects.filter(trade=new_trade).update(status=ReviewStatus.CONFIRMED)
    # Two banks.
    banks = [Bank.objects.create(name=f"Test Bank {x}", swift_code=f"TEST{x}XXX") for x in "PQ"]
    # Made-up times, the second draft earlier for submit and later for send.
    times = [
        (datetime(2026, 3, 2, 5, 0, tzinfo=INDIA), datetime(2026, 3, 4, 9, 30, tzinfo=INDIA)),
        (datetime(2026, 3, 1, 8, 15, tzinfo=INDIA), datetime(2026, 3, 5, 11, 0, tzinfo=INDIA)),
    ]
    # One draft per bank.
    for bank, (submitted, sent) in zip(banks, times, strict=True):
        # Sent draft.
        LCApplication.objects.create(
            trade=new_trade, bank=bank, quantity_mt=500, amount=250000, status="sent",
            submitted_at=submitted, sent_at=sent, decided_at=timezone.now(),
        )  # fmt: skip
    # Trade.
    return new_trade


def test_mis_rows_carry_the_dates_of_their_own_lc(mis_world, api):
    """Each bank row shows when its own LC was submitted and sent, in India time (Q-S6-F17-1)."""
    # MIS rows.
    rows = api[0].get("/api/mis").json()["rows"]
    # One pair for each bank.
    assert {(r["dates"]["lcSubmitted"], r["dates"]["lcSent"]) for r in rows} == {
        ("2026-03-02T05:00+05:30", "2026-03-04T09:30+05:30"),
        ("2026-03-01T08:15+05:30", "2026-03-05T11:00+05:30"),
    }


def test_mis_rows_without_lc_have_null_lc_dates(new_trade, api):
    """A confirmed trade with no LC draft has null LC dates."""
    # TC confirmed.
    TradeConfirmation.objects.filter(trade=new_trade).update(status=ReviewStatus.CONFIRMED)
    # Dates of the one row.
    dates = api[0].get("/api/mis").json()["rows"][0]["dates"]
    # Null.
    assert (dates["lcSubmitted"], dates["lcSent"]) == (None, None)


def sheet_of(client, url: str, title: str) -> tuple:
    """The header row holding a column title, and the rows under it, of a downloaded Excel file."""
    # Sheet values.
    rows = list(load_workbook(io.BytesIO(client.get(url).content)).active.iter_rows(values_only=True))
    # Header row.
    header = next(row for row in rows if title in row)
    # Header and the rows after it.
    return header, rows[rows.index(header) + 1 :]


def test_mis_export_has_lc_date_columns(mis_world, api):
    """The MIS Excel file has the LC submitted and LC sent columns, in the order of the screen."""
    # Export.
    url = api[0].post("/api/exports/mis", {"filters": {}}, format="json").json()["url"]
    # Header and data rows.
    header, rows = sheet_of(api[0], url, "LC draft submitted")
    # Place of the new columns.
    at = header.index("LC draft submitted")
    # With the approval between them, as on screen.
    assert header[at : at + 4] == ("LC draft submitted", "LC draft approved", "LC sent to bank", "LC issued")
    # The times of the first bank's LC.
    assert (rows[0][at], rows[0][at + 2]) == ("2026-03-02T05:00+05:30", "2026-03-04T09:30+05:30")


def test_measures_export_gives_the_five_measures(mis_world, api):
    """POST /api/exports/mis-measures gives a file link; the file has one row per measure."""
    # Export.
    answer = api[0].post("/api/exports/mis-measures", {"filters": {}}, format="json")
    # A file link.
    assert answer.status_code == 201 and answer.json()["url"].startswith("/api/files/rep-")
    # Header and data rows.
    header, rows = sheet_of(api[0], answer.json()["url"], "Measure")
    # Measure name to value.
    found = {row[0]: row[1] for row in rows}
    # Two columns, five measures; no unlinked email in this world.
    assert header[:2] == ("Measure", "Value") and len(found) == 5
    # Counted as on the screen.
    assert found["Emails not linked to a trade (all emails, not only the filtered trades)"] == 0
    # A measure with no data reads as on the screen.
    assert found["Differences between TC and contract, per trade"] == "No data yet"


def test_measures_export_needs_the_mis_right(mis_world, make_user):
    """A user without the MIS view right gets 403."""
    # Import/Export user (no MIS right).
    stranger = client_for(make_user(Role.IMPORT_EXPORT))
    # Refused.
    assert stranger.post("/api/exports/mis-measures", {"filters": {}}, format="json").status_code == 403
