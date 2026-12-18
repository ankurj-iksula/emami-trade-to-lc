"""Module: tests / revision changes and the commodity reader.
A pending revised TC lists only
the fields that changed, with the value now and the value in the revision. The local reader takes
the commodity from a commodity line and never from an origin line. Every value here is made up.
Scope: SOW step 1; BRD S1-A01, S2-D02; defaults Q1, Q5
"""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.extraction.local_ai import LocalAIClient
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.schemas import TRADE_CONFIRMATION
from apps.mailbox.models import DocumentKind
from apps.trades.models import Trade
from apps.trades.revision import pending_of
from apps.trades.revision_changes import changes_between, same
from tests.test_revision_and_pick import send_revision
from tests.test_steps_1_2 import approve_step_1

# Made-up TC lines where an origin line sits next to the commodity.
ORIGIN_FIRST_SAMPLES = (
    "Commodity origin: Argentine origin\nCommodity: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Product origin: Argentine origin\nDescription of goods: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Commodity Origin Argentine origin\nCommodity: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Origin: Argentine origin\nGoods: Crude Sunflower Oil",
)


def detail(client, trade) -> dict:
    """Purpose:  The whole trade screen.
    Inputs:   client; trade.
    Output:   the TradeDetail dict.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One GET.
    return client.get(f"/api/trades/{trade.pk}").json()


def test_pending_revision_lists_only_changed_fields(new_trade, api, mail_world):
    """A revised TC that changes only the quantity lists that one field with from and to."""
    # Client.
    client, _ = api
    # Step 1 done.
    approve_step_1(client, new_trade)
    # Revised TC with 6,000 MT.
    send_revision(mail_world, "Trade confirmation TST-TC-001 rev")
    # Screen shape.
    pending = detail(client, new_trade)["pendingRevision"]
    # Only the quantity.
    assert pending["changes"] == [
        {"key": "quantity", "label": "Quantity", "from": "5,000 MT", "to": "6,000 MT"}
    ]
    # Fresh trade, so nothing is cached.
    trade = Trade.objects.get(pk=new_trade.pk)
    # A constant number of queries.
    with CaptureQueriesContext(connection) as queries:
        # Built again.
        pending_of(trade)
    # The document record and both readings' fields.
    assert len(queries) <= 2


def reading_of(values: dict[str, str]) -> Extraction:
    """Purpose:  A made-up TC reading holding the given values.
    Inputs:   values - field key to value.
    Output:   the reading.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # The reading.
    reading = Extraction.objects.create(kind=DocumentKind.TRADE_CONFIRMATION, reader="email_body")
    # One field per value, labelled with a capital first letter.
    for position, (key, value) in enumerate(values.items()):
        # One field.
        ExtractedField.objects.create(
            extraction=reading, key=key, label=key.title(), position=position, extracted_value=value
        )
    # Done.
    return reading


@pytest.mark.django_db
def test_changes_trim_text_and_compare_numbers():
    """Outer spaces and number formats do not count as changes; a new or emptied field does."""
    # Current reading.
    old = reading_of({"price": "1174", "basis": "CNF Test Port", "broker": "Test Broking", "tolerance": ""})
    # Held reading.
    new = reading_of({"price": "1,174.00", "basis": "  CNF Test Port ", "broker": "", "tolerance": "2%"})
    # Only the emptied broker and the new tolerance.
    assert changes_between(old.pk, new.pk) == [
        {"key": "broker", "label": "Broker", "from": "Test Broking", "to": None},
        {"key": "tolerance", "label": "Tolerance", "from": None, "to": "2%"},
    ]
    # Nothing differs: an empty list.
    assert changes_between(old.pk, old.pk) == []
    # Text that only looks like a number stays text.
    assert (same("5,000 MT", "5000 MT"), same("5,000", "5000.0")) == (False, True)


@pytest.mark.parametrize("text", ORIGIN_FIRST_SAMPLES)
def test_commodity_read_from_its_own_line(text):
    """The commodity comes from the commodity, product, goods or description of goods line."""
    # Every TC field.
    readings = {item.key: item.value for item in LocalAIClient().extract(TRADE_CONFIRMATION, text, "")}
    # Commodity from its own line; origin still from the origin line.
    assert (readings["commodity"], readings["origin"]) == ("Crude Sunflower Oil", "Argentine origin")


def test_country_of_origin_is_read_as_origin():
    """A "Country of origin" line gives the origin and is never the commodity."""
    # Made-up lines.
    text = "Country of origin: Testland\nCommodity: Crude Sunflower Oil"
    # Every TC field.
    readings = {item.key: item.value for item in LocalAIClient().extract(TRADE_CONFIRMATION, text, "")}
    # Both right.
    assert (readings["commodity"], readings["origin"]) == ("Crude Sunflower Oil", "Testland")
