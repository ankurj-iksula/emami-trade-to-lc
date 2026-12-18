"""Module: tests / review rules of steps 1 and 2 accepted on 18 December 2026.
Required TC fields, month-only shipment windows, values entered by hand, documents that cannot be
read or are not in English, and the six compared terms with their exact text match. Values are made up.
Scope: BRD S1-A04, S1-F05, S1-M01, S2-F01, S2-M01; defaults Q4, Q-S1-M02-1, Q-S1-F05-1, Q-P-M10-1
"""

import io
from datetime import date

import pytest

from apps.core.audit import trade_history
from apps.extraction.language import is_english
from apps.extraction.models import Extraction
from apps.masters.models import AppSetting
from apps.trades.models import SalesContract, Trade
from apps.trades.reconcile import compare_field
from apps.trades.values import date_window
from tests.conftest import TC_TEXT
from tests.test_links import SC_TEXT, arrive, row_of
from tests.test_mailbox_api import word_upload
from tests.test_revision_and_pick import act, field
from tests.test_steps_1_2 import approve_step_1, decide

# A made-up French contract: same kind of document, no English words.
FRENCH = (
    "Contrat de vente entre le vendeur et l'acheteur. La marchandise est livree au port indique par "
    "l'acheteur avant la fin du mois. Le prix est fixe en dollars par tonne et le paiement se fait par "
    "credit documentaire irrevocable ouvert dans une banque de premier rang."
)


def outcome(key: str, left: str, right: str) -> str:
    """The outcome of one compared term."""
    # One line.
    return compare_field(key, key, left, right).outcome


@pytest.mark.parametrize(
    ("key", "left", "right"),
    [
        ("origin", "Any origin except Paraguay", "Paraguay"),
        ("quantity", "5,000 MT, +/- 2%", "5,000 MT, +/- 10%"),
        ("quantity", "5,000 MT, 2% seller's option", "5,000 MT, 2% buyer's option"),
        ("payment", "LC at sight, third party documents allowed", "LC at sight, third party documents"),
        ("quality", "Edible grade, FFA max 1%", "Feed grade, FFA max 1%"),
    ],
)
def test_real_differences_are_shown(key, left, right):
    """Two texts that mean different things are a difference, however many words they share."""
    # A user decides.
    assert outcome(key, left, right) == "variance"


@pytest.mark.parametrize(
    ("key", "left", "right"),
    [
        ("quantity", "5,000 MT, 2% seller's option", "5,000.000 Metric Tonnes, 2.00% at Sellers option"),
        ("payment", "100% LC at sight", "LC AT SIGHT - 100%"),
        ("origin", "The Argentina", "argentina"),
    ],
)
def test_same_terms_written_differently_match(key, left, right):
    """Case, punctuation, filler words and units make no difference."""
    # No decision needed.
    assert outcome(key, left, right) == "match"


@pytest.mark.parametrize("text", ["AUG '25", "August 2025", "Aug-25", "Aug-2025", "01 Aug '25 - 31 Aug '25"])
def test_short_years_and_months_are_read(text):
    """Two-digit years and month-only windows give the first and the last day."""
    # Whole month.
    assert date_window(text) == (date(2025, 8, 1), date(2025, 8, 31))


def test_day_and_month_alone_is_not_a_year():
    """ "Aug 25" may be a day, so it is not read as August 2025."""
    # Not guessed.
    assert date_window("Aug 25") == (None, None)


def test_month_only_window_is_proposed_and_must_be_confirmed(mail_world, api):
    """A TC that says "AUG '25" proposes both days, marked as worked out, and never checks itself."""
    # A confident reading still needs the user when it was worked out.
    AppSetting.objects.filter(key="confidence_high").update(value="1")
    # Month only.
    arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT.replace("01 Aug - 31 Aug 2025", "AUG '25"))
    # The trade.
    trade = Trade.objects.get()
    # The window on screen.
    shown = field(api[0], trade, "shipment_window")
    # Proposed, marked, with the text as written.
    assert (shown["value"], shown["worked"], shown["checked"]) == ("01 Aug 2025 - 31 Aug 2025", True, False)
    # Original text is kept for the user.
    assert "AUG '25" in shown["raw"]
    # Confirmed by the user.
    assert act(api[0], trade, {"type": "checkField", "key": "shipment_window"}).status_code == 200
    # Now checked.
    assert field(api[0], trade, "shipment_window")["checked"] is True


def test_approval_names_each_missing_required_field(mail_world, api):
    """Step 1 is refused while a required field is empty; a value typed by hand is marked and accepted."""
    # No origin in the TC.
    arrive(mail_world, "Trade confirmation TST-TC-001", TC_TEXT.replace("Origin: Argentina\n", ""))
    # The trade.
    trade = Trade.objects.get()
    # Every field checked, also the empty one.
    with pytest.raises(AssertionError):
        # The approval inside is refused.
        approve_step_1(api[0], trade)
    # The reason names the field.
    refused = act(api[0], trade, {"type": "approveStep", "step": 1})
    # Plain sentence.
    assert refused.status_code == 409 and "Enter by hand: Origin." in refused.content.decode()
    # Typed by hand.
    act(api[0], trade, {"type": "editField", "key": "origin", "value": "Argentina"})
    # Marked, and in the history.
    assert field(api[0], trade, "origin")["manual"] is True
    # Audit sentence.
    assert trade_history(trade.pk).filter(note__startswith="Entered by hand").exists()
    # Approved now.
    assert act(api[0], trade, {"type": "approveStep", "step": 1}).status_code == 200


def test_tc_has_no_price_basis(new_trade, api):
    """The price basis is not a TC field; it comes from the contract's parity."""
    # Keys on screen.
    keys = {row["key"] for row in api[0].get(f"/api/trades/{new_trade.pk}").json()["tcFields"]}
    # Not there.
    assert "basis" not in keys


def test_tc_number_in_use_is_refused(new_trade, api):
    """A TC number typed on one trade that another trade has is refused and not stored."""
    # Another trade.
    Trade.objects.create(tc_reference="TST-TC-900")
    # Typed.
    edit = {"type": "editField", "key": "contract_no", "value": "TST-TC-900"}
    # Refused.
    assert act(api[0], new_trade, edit).status_code == 409
    # Old value stays.
    assert field(api[0], new_trade, "contract_no")["value"] == "TST-TC-001"
    # A free number is taken over at once.
    assert act(api[0], new_trade, edit | {"value": "TST-TC-901"}).status_code == 200
    # On the trade.
    assert Trade.objects.get(pk=new_trade.pk).tc_reference == "TST-TC-901"


def test_wrongly_read_value_can_be_cleared(new_trade, api):
    """Clearing a value keeps it empty instead of showing the reading again."""
    # Cleared.
    act(api[0], new_trade, {"type": "editField", "key": "broker", "value": ""})
    # Stays empty.
    assert field(api[0], new_trade, "broker")["value"] == ""


@pytest.fixture
def linked(new_trade, api, mail_world):
    """A trade at Step 2 with its contract."""
    # Step 1 done.
    approve_step_1(api[0], new_trade)
    # Contract arrives.
    arrive(mail_world, "Sales contract ALPHA-520-77 / TST-TC-001", SC_TEXT)
    # The trade.
    return new_trade


def rows_of(client, trade) -> dict[str, dict]:
    """The comparison rows by label."""
    # By label.
    return {row["field"]: row for row in client.get(f"/api/trades/{trade.pk}").json()["compare"]}


def test_only_the_six_terms_are_compared(linked, api):
    """Seller, commodity, price basis and the numbers are not compared; both records still show them."""
    # Labels.
    assert set(rows_of(api[0], linked)) <= {
        "Quantity",
        "Price",
        "Shipment period",
        "Payment terms",
        "Quality",
        "Origin",
    }


def test_comparison_follows_an_edited_contract_term(linked, api):
    """Editing a contract term compares again; decisions on other lines stay."""
    # Open lines.
    rows = rows_of(api[0], linked)
    # One decision on the quantity (the contract has no tolerance).
    assert decide(api[0], linked, rows["Quantity"], ("accepted", "Agreed by phone")) == 200
    # The origin is corrected to the TC value.
    edit = {"type": "editField", "doc": "contract", "key": "origin", "value": "Argentina"}
    # Saved.
    assert act(api[0], linked, edit).status_code == 200
    # Fresh rows.
    rows = rows_of(api[0], linked)
    # The origin matches now and the decision on the quantity is still there.
    assert (rows["Origin"]["kind"], rows["Quantity"]["decision"]) == ("match", "accepted")
    # A changed quantity needs a new decision.
    act(api[0], linked, edit | {"key": "quantity", "value": "4,000 MT"})
    # Cleared.
    assert rows_of(api[0], linked)["Quantity"]["decision"] is None


def test_contract_dates_worked_out_from_a_month_need_a_check(new_trade, api, mail_world):
    """A contract period "August 2025" gives both days, marked, and blocks approval until confirmed."""
    # Step 1 done.
    approve_step_1(api[0], new_trade)
    # Month only.
    body = SC_TEXT.replace("01.Aug 2025 - 31.Aug 2025", "August 2025")
    # Arrives.
    arrive(mail_world, "Sales contract ALPHA-520-77 / TST-TC-001", body)
    # Last day worked out.
    last = field(api[0], new_trade, "latestShipment", "contractFields")
    # Marked.
    assert (last["value"], last["worked"]) == ("31 Aug 2025", True)
    # Refused with the reason.
    answer = act(api[0], new_trade, {"type": "approveStep", "step": 2})
    # Named.
    assert "Confirm the shipment dates" in answer.content.decode()


def test_contract_clauses_are_read_as_text(new_trade, api, mail_world):
    """Clauses the LC draft needs are separate text fields of the contract."""
    # One clause written.
    arrive(
        mail_world, "Sales contract / TST-TC-001", SC_TEXT + "\nAdditional conditions: Third party documents"
    )
    # On the terms card.
    clause = field(api[0], new_trade, "clause.conditions", "contractFields")
    # Kept as written.
    assert clause["value"] == "Third party documents"


def broken_upload(name: str) -> io.BytesIO:
    """A file with the right name that nobody can read."""
    # Not a real document.
    file = io.BytesIO(b"not a document")
    # Named for the upload.
    file.name = name
    # File.
    return file


def test_unreadable_upload_is_kept_for_typing(api, mail_world):
    """A contract file that cannot be read is stored with empty fields, not refused."""
    # Upload.
    form = {"file": broken_upload("contract.pdf"), "kind": "sales_contract"}
    # Accepted.
    answer = api[0].post("/api/uploads", form, format="multipart")
    # A contract-only trade with its record.
    trade = SalesContract.objects.get().trade
    # Linked.
    assert (answer.status_code, answer.json()["trade"]) == (201, str(trade.pk))
    # The document list says it could not be read.
    assert api[0].get(f"/api/trades/{trade.pk}").json()["documents"][0]["extraction"] == "unreadable"


def test_document_in_another_language_is_marked_and_not_read(api, mail_world):
    """A French contract is stored, marked "not English", with empty fields."""
    # Upload.
    form = {"file": word_upload("contrat.docx", FRENCH), "kind": "sales_contract"}
    # Accepted.
    api[0].post("/api/uploads", form, format="multipart")
    # Its reading.
    reading = Extraction.objects.get()
    # Marked and empty.
    assert reading.not_english and not reading.fields.exclude(extracted_value="").exists()
    # Shown on the trade.
    trade = SalesContract.objects.get().trade
    # As a state of the document.
    assert api[0].get(f"/api/trades/{trade.pk}").json()["documents"][0]["extraction"] == "notEnglish"


def test_email_in_another_language_is_marked_in_the_list(api, mail_world):
    """An email in another language says so in the mail list, also when its type is not known."""
    # French email.
    email = arrive(mail_world, "Contrat", FRENCH)
    # Its row.
    assert row_of(api[0], f"in-{email.pk}")["notEnglish"] is True
    # Another alphabet.
    assert not is_english("\u0434\u043e\u0433\u043e\u0432\u043e\u0440 " * 6)


def test_english_documents_are_not_marked():
    """The made-up English documents, short texts and number lists count as English."""
    # All readable.
    assert all(is_english(text) for text in (TC_TEXT, SC_TEXT, "Bonjour", "1 2 3 " * 50, ""))
