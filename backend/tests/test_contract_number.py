"""Module: tests / the seller's contract number is the common key of the documents.
It is written with and without the seller's prefix. Every value is made up.
Scope: default Q-S1-F01-1 (decision D30)
"""

import pytest

from apps.extraction.models import Extraction
from apps.trades.links import is_same_number, trade_by_contract
from apps.trades.models import Stage, Trade
from apps.vessels.intake import link_waiting
from apps.vessels.models import VesselNomination
from tests.helpers import contract_of


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        ("77001122", "520/77001122", True),
        ("520 / 77001122", "77001122", True),
        ("520/77001122", "520/77001122", True),
        ("520/77001122", "610/77001122", False),
        ("77001122", "7700112", False),
        ("SC/2025/001", "001", False),
    ],
)
def test_prefix_of_a_contract_number_does_not_matter(left, right, same):
    """Only a missing prefix is accepted; two different prefixes are two contracts."""
    # Both ways round.
    assert is_same_number(left, right) is same and is_same_number(right, left) is same


@pytest.mark.parametrize(("stored", "written"), [("520/77001122", "77001122"), ("77001122", "520/77001122")])
def test_document_finds_its_trade_by_either_spelling(db, stored, written):
    """The contract number on the trade is found, and a longer number is not."""
    # The trade.
    trade = Trade.objects.create(contract_reference=stored)
    # Another one.
    Trade.objects.create(contract_reference="177001122")
    # Found.
    assert trade_by_contract([written]) == trade


def test_number_in_the_contract_under_review_is_found(db):
    """The number read from a contract that is not approved yet counts too."""
    # A trade with its contract in review.
    trade = Trade.objects.create(stage=Stage.CONTRACT)
    # The reading.
    contract_of(trade, {"contractNo": "520/77001122"})
    # Found.
    assert trade_by_contract(["77001122"]) == trade


def test_waiting_nomination_is_linked_by_the_other_spelling(db):
    """A nomination that came before the contract is linked when the contract is approved."""
    # The nomination.
    reading = Extraction.objects.create(kind="vessel_nomination", status="ready")
    # With its reading.
    waiting = VesselNomination.objects.create(vessel_name="MT TEST", reference="77001122", extraction=reading)
    # The trade.
    trade = Trade.objects.create(contract_reference="520/77001122")
    # Step 2 approved.
    link_waiting(trade, None)
    # Linked.
    waiting.refresh_from_db()
    # To the trade.
    assert waiting.trade == trade
