"""Module: tests / gaps found while walking a trade through the screens.
A Word form added on screen produces the pack; a linked bank reply reaches the comparison; a shipment
period on one line gives both dates; two reference numbers are shown for information; names are full names.
Scope: BRD S2-A01, S2-A02, S4-A04, S4-A08, S5-W08
"""
# ruff: noqa: F811 - pytest fixtures are named as arguments

import pytest
from django.core.files.base import ContentFile

from apps.core.names import display_name
from apps.core.providers import file_store
from apps.extraction import review
from apps.extraction.models import ExtractedField, Extraction
from apps.financing.models import BankQuote, FinancingRequest
from apps.financing.quotes import on_bank_quote
from apps.mailbox.models import DocumentKind
from apps.masters.models import BankTemplate
from apps.trades.models import Trade
from apps.trades.reconcile import compare_field
from apps.trades.shipment import split_period
from tests.test_step_4 import act, at_step_4, reply, world  # noqa: F401 - fixtures used by name
from tests.test_step_5 import TEMPLATE_TEXT, docx_bytes, pack
from tests.test_step_5 import act as act_lc
from tests.test_step_5 import world as lc_world  # noqa: F401 - fixture used by name


def generate(lc_world):
    """Make the drafts, then generate the first bank's pack."""
    # Drafts.
    act_lc(lc_world["users"][0], lc_world["trade"], {"type": "createLc"})
    # One command.
    body = {"type": "generatePack", "bank": str(lc_world["banks"][0].pk)}
    # Its answer.
    return act_lc(lc_world["users"][0], lc_world["trade"], body)


def test_form_added_on_screen_is_read_for_the_pack(lc_world):
    """A form in the file store is read like one from the admin page; a lost file is named."""
    # Imported here: the private helper under test.
    from apps.lc.generate import read_template  # noqa: PLC0415

    # Word form stored the way the screen and the Excel loader store it.
    content = docx_bytes(TEMPLATE_TEXT)
    # Its row.
    row = BankTemplate.objects.create(
        bank=lc_world["banks"][0],
        document_name="Annexure",
        file_name="a.docx",
        blob_path=file_store().save("bank_templates", "a.docx", content),
    )
    # Same bytes back.
    assert read_template(row) == content
    # Pack of the first bank.
    docs = pack(generate(lc_world), lc_world["banks"][0])["docs"]
    # Both of its forms are generated.
    assert {doc["name"] for doc in docs if doc["state"] == "ready"} == {"LC application form", "Annexure"}
    # Form from the admin page still works.
    old = BankTemplate.objects.create(
        bank=lc_world["banks"][1], document_name="Old", template_file=ContentFile(content, "o.docx")
    )
    # Same bytes back.
    assert read_template(old) == content
    # File lost from storage.
    BankTemplate.objects.filter(pk=row.pk).update(blob_path="bank_templates/gone.docx")
    # The pack names the form.
    assert "Annexure" in generate(lc_world).json()["detail"]


def linked_reply(at_step_4, sender: str, bank_name: str):
    """Purpose:  Put two banks on the request, then link an unmatched reply to the trade.
    Inputs:   at_step_4 - the fixture; sender - reply address; bank_name - bank named in the reply.
    Output:   the request, or None when no bank fits.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Both banks.
    for bank in (at_step_4["bank"], at_step_4["bank2"]):
        # Half each.
        act(at_step_4["a"], at_step_4["trade"], {"type": "setAllocation", "bank": str(bank.pk), "qty": 2500})
    # Reply with no reference.
    reading = reply("Rates for you", {"funding_code": "FC-7", "bank_name": bank_name})
    # Its sender.
    reading.email.sender = sender
    # Saved.
    reading.email.save(update_fields=["sender"])
    # Linked by Treasury.
    return on_bank_quote(reading, trade=at_step_4["trade"])


@pytest.mark.parametrize(
    ("sender", "named", "stored"),
    [
        ("bank", "", True),
        ("desk@emamiagrotech.com", "bank", True),
        ("desk@emamiagrotech.com", "Some other bank", False),
        ("someone@outside.example", "bank", False),
    ],
)
def test_linked_reply_reaches_the_right_bank(at_step_4, sender, named, stored):
    """The bank's own address is enough; a forward must name the bank; an outsider never counts."""
    # The bank that quoted.
    bank = at_step_4["bank"]
    # Its address and name where the case asks for them.
    request = linked_reply(
        at_step_4,
        bank.rfq_email if sender == "bank" else sender,
        bank.name.upper() if named == "bank" else named,
    )
    # Stored on that bank's line, or nowhere.
    found = list(BankQuote.objects.values_list("allocation__bank_id", "funding_code"))
    # Checked.
    assert (found, request is not None) == ([(bank.pk, "FC-7")] if stored else [], stored)


def test_corrected_link_moves_the_quote(at_step_4):
    """A reply linked to the wrong trade first leaves that trade when the link is corrected."""
    # Linked to the first trade.
    wrong = linked_reply(at_step_4, at_step_4["bank"].rfq_email, "")
    # The same bank on another trade's request.
    other = Trade.objects.create(stage=at_step_4["trade"].stage)
    # Its request.
    request = FinancingRequest.objects.create(
        trade=other, nomination=other.nominations.create(vessel_name="MT TEST MOON", status="approved")
    )
    # Its bank line.
    line = request.allocations.create(bank=at_step_4["bank"], allocated_mt=100)
    # Link corrected.
    on_bank_quote(Extraction.objects.get(kind=DocumentKind.BANK_QUOTE), trade=other)
    # Only on the right trade now.
    assert BankQuote.objects.get().allocation == line and wrong.trade != other


def contract_reading(first: str, last: str, body: str = "") -> Extraction:
    """Purpose:  A made-up contract reading with the two shipment terms.
    Inputs:   first, last - values read; body - a different value in the email body.
    Output:   the reading.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The reading.
    reading = Extraction.objects.create(kind=DocumentKind.SALES_CONTRACT, reader="pdf")
    # Both terms.
    for position, (key, value, other) in enumerate(
        (("shipmentFrom", first, body), ("latestShipment", last, ""))
    ):
        # One field.
        ExtractedField.objects.create(
            extraction=reading, key=key, label=key, position=position, extracted_value=value, body_value=other
        )
    # Done.
    return reading


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [
        ("05 Jan 2027 - 31 Jan 2027", "", ("05 Jan 2027", "31 Jan 2027")),
        ("05 Jan 2027", "31 Jan 2027", ("05 Jan 2027", "31 Jan 2027")),
        ("05 Jan 2027 - 31 Jan 2027", "28 Jan 2027", ("05 Jan 2027 - 31 Jan 2027", "28 Jan 2027")),
        ("05 Jan 2027", "", ("05 Jan 2027", "")),
        ("as agreed", "", ("as agreed", "")),
    ],
)
def test_shipment_period_gives_both_dates(first, last, expected):
    """A period on one line is split; a date the contract states itself is never replaced."""
    # Reading.
    reading = contract_reading(first, last)
    # Split.
    split_period(reading)
    # Values after it.
    values = review.values_of(reading)
    # Both terms.
    assert (values.get("shipmentFrom", ""), values.get("latestShipment", "")) == expected


@pytest.mark.django_db
def test_different_period_in_the_body_is_split_too():
    """Only the day that differs in the email body is shown as a difference."""
    # Same first day, another last day.
    reading = contract_reading("05 Jan 2027 - 31 Jan 2027", "", "05 Jan 2027 - 20 Jan 2027")
    # Split.
    split_period(reading)
    # Body values.
    assert list(reading.fields.order_by("position").values_list("body_value", flat=True)) == [
        "",
        "20 Jan 2027",
    ]


@pytest.mark.parametrize(
    ("left", "right", "outcome"),
    [("T/1", "T/1", "match"), ("NF/TC/0312/26", "NF/SC/0312/26", "info"), ("T/1", "", "missing")],
)
def test_two_reference_numbers_are_for_information(left, right, outcome):
    """Two numbers are not called a match, and need no decision."""
    # One line.
    assert compare_field("contractNo", "Contract number", left, right).outcome == outcome


def test_financing_names_people_by_full_name(at_step_4, django_user_model):
    """The history shows the full name, not the sign-in name."""
    # A change by the Treasury user.
    body = {"type": "setAllocation", "bank": str(at_step_4["bank"].pk), "qty": 5000}
    # Every user gets a full name.
    django_user_model.objects.update(first_name="Test", last_name="Person")
    # Changed.
    log = act(at_step_4["a"], at_step_4["trade"], body).json()["log"]
    # Full name; nobody gives the word for it.
    assert log[0]["who"] == "Test Person" and display_name(None, "System") == "System"
