"""Module: tests / closed financing requests, revision changes and the commodity reader.
A financing request closed by a vessel substitution shows as closed with a plain reason, is listed
on the trade screen, and refuses every financing command with 409. A pending revised TC lists only
the fields that changed, with the value now and the value in the revision. The local reader takes
the commodity from a commodity line and never from an origin line. Every value here is made up.
Scope: SOW steps 1 and 4; BRD S1-A01, S2-D02, S4-M04; defaults Q1, Q5, Q-S4-M04-1
"""

# ruff: noqa: F811 - the Step 4 fixtures are imported and then used by name, as pytest does.

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.roles import Role
from apps.extraction.local_ai import LocalAIClient
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.schemas import TRADE_CONFIRMATION
from apps.financing import records
from apps.financing.closed import CLOSED_REASON
from apps.financing.closed_view import closed_section
from apps.financing.models import FinancingRequest
from apps.mailbox.models import DocumentKind
from apps.trades.models import Trade
from apps.trades.revision import pending_of
from apps.trades.revision_changes import changes_between, same
from apps.vessels.models import VesselNomination
from tests.test_revision_and_pick import send_revision
from tests.test_step_4 import act, allocate, at_step_4, financing, world  # noqa: F401 - fixtures used by name
from tests.test_steps_1_2 import approve_step_1

# Made-up TC lines where an origin line sits next to the commodity.
ORIGIN_FIRST_SAMPLES = (
    "Commodity origin: Argentine origin\nCommodity: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Product origin: Argentine origin\nDescription of goods: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Commodity Origin Argentine origin\nCommodity: Crude Sunflower Oil\nOrigin: Argentine origin",
    "Origin: Argentine origin\nGoods: Crude Sunflower Oil",
)


def substitute(world) -> str:
    """Purpose:  Replace the trade's vessel after bank A was allocated, as Step 3 would.
    Inputs:   world - the Step 4 world.
    Output:   the id of the request that was closed.
    Errors:   AssertionError when a call fails.
    Security: test data only.
    Scope:    tooling
    """
    # Bank A on the first vessel's request.
    allocate(world, 5000)
    # The first vessel's request.
    old_id = financing(world["a"], world["trade"])["id"]
    # The first vessel is substituted.
    world["trade"].nominations.update(status=VesselNomination.Status.REPLACED)
    # A new approved vessel.
    VesselNomination.objects.create(trade=world["trade"], vessel_name="MT TEST MOON", status="approved")
    # Step 3's hook opens the new request and closes the old one.
    records.create_on_vessel_approval(world["trade"], None)
    # Closed id.
    return old_id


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


def test_substituted_request_shows_closed_and_listed(at_step_4):
    """The new request is shown open; the old one is listed as closed with reason, time and banks."""
    # Vessel replaced.
    old_id = substitute(at_step_4)
    # Screen.
    screen = detail(at_step_4["a"], at_step_4["trade"])
    # The live request for the new vessel, not closed.
    block = screen["financing"]
    # Open, with no closed values.
    assert (block["vessel"], block["status"], block["closedReason"], block["closedAt"]) == (
        "MT TEST MOON",
        "open",
        None,
        None,
    )
    # One earlier closed request at the top level, in the Financing shape.
    (entry,) = screen["closedFinancing"]
    # Closed with the plain reason, the old vessel and bank A.
    assert (entry["id"], entry["status"], entry["closedReason"], entry["vessel"], entry["alloc"]) == (
        old_id,
        "closed",
        CLOSED_REASON,
        "MT TEST STAR",
        {str(at_step_4["bank"].pk): 5000.0},
    )
    # Local time to the minute.
    assert entry["closedAt"].startswith(timezone.localdate().isoformat())


def test_closed_financing_hides_costs(at_step_4):
    """A Trade user sees the closed request without its funding code."""
    # Vessel replaced.
    substitute(at_step_4)
    # The closed request's quote as a Trade user sees it.
    (entry,) = detail(at_step_4["trade_user"], at_step_4["trade"])["closedFinancing"]
    # No funding code.
    assert entry["quotes"][str(at_step_4["bank"].pk)]["fundingCode"] is None


def test_closed_financing_keeps_queries_constant(at_step_4, make_user, django_assert_max_num_queries):
    """The closed requests and their bank lines are read in a fixed number of queries."""
    # Vessel replaced twice, so two requests are closed.
    substitute(at_step_4)
    # The second one is substituted too.
    at_step_4["trade"].nominations.update(status=VesselNomination.Status.REPLACED)
    # A third vessel.
    VesselNomination.objects.create(trade=at_step_4["trade"], vessel_name="MT TEST SUN", status="approved")
    # Hook again.
    records.create_on_vessel_approval(at_step_4["trade"], None)
    # Treasury user.
    user = make_user(Role.TREASURY)
    # Requests, live check, lines, and the user's roles.
    with django_assert_max_num_queries(5):
        # Two closed requests.
        assert len(closed_section(at_step_4["trade"], user)["closedFinancing"]) == 2


def test_command_on_closed_request_gets_409(at_step_4):
    """A command naming the closed request is refused with a plain sentence; the live one works."""
    # Vessel replaced.
    old_id = substitute(at_step_4)
    # Trade, client and bank.
    trade, client, bank = at_step_4["trade"], at_step_4["a"], str(at_step_4["bank"].pk)
    # Command naming the closed request.
    response = act(client, trade, {"type": "setAllocation", "bank": bank, "qty": 100, "request": old_id})
    # 409 in plain words.
    assert response.status_code == 409 and "closed" in response.json()["detail"]
    # The live request still takes commands.
    live_id = financing(client, trade)["id"]
    # Accepted.
    assert (
        act(client, trade, {"type": "addAllocationBank", "bank": bank, "request": live_id}).status_code == 200
    )


def test_trade_with_only_a_closed_request(at_step_4):
    """With no live request the closed one is shown closed, and every command answers 409."""
    # Trade and client.
    trade, client = at_step_4["trade"], at_step_4["a"]
    # The only request closed.
    FinancingRequest.objects.filter(trade=trade).update(
        status=FinancingRequest.Status.SUBSTITUTED, closed_at=timezone.now()
    )
    # Screen.
    screen = detail(client, trade)
    # Shown closed with the reason, and not repeated in the list.
    assert (
        screen["financing"]["status"],
        screen["financing"]["closedReason"],
        screen["closedFinancing"],
    ) == (
        "closed",
        CLOSED_REASON,
        [],
    )
    # Commands refused.
    for body in (
        {"type": "addAllocationBank", "bank": str(at_step_4["bank"].pk)},
        {"type": "submitAllocation"},
    ):
        # 409.
        assert act(client, trade, body).status_code == 409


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
