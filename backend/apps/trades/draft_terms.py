"""Module: trades / terms shown before the TC is confirmed.
A trade's own columns are filled only when Step 1 is approved. Until then the trade list shows the
values read from the TC (as edited in review), so a new trade never shows as "0 MT" with no
commodity. Nothing is saved: the values are applied to an unsaved copy of the trade.
Scope: BRD S1-W05 (new trade in the queue), SOW step 6 automation line 2 (stage-wise view)
"""

from apps.extraction import review
from apps.trades.apply import apply_values
from apps.trades.confirmation import tc_reading
from apps.trades.detail import register_card, terms_of
from apps.trades.models import ReviewStatus, Trade

# List keys that always come from the trade itself.
OWN_KEYS = ("id", "received", "tc")


def unsaved_copy(trade: Trade) -> Trade:
    """Purpose:  A new, unsaved Trade holding the same column values.
    Inputs:   trade - the stored trade.
    Output:   the copy; changing it never changes the stored trade or its cached relations.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-W05
    """
    # Every stored column, by its attribute name.
    return Trade(**{field.attname: getattr(trade, field.attname) for field in Trade._meta.concrete_fields})


def draft_card(trade: Trade) -> dict:
    """Purpose:  List terms from the TC reading while Step 1 is still under review.
    Inputs:   trade - the trade.
    Output:   terms to show over the empty trade columns; {} once the TC is confirmed or absent.
    Errors:   none.
    Security: none; read only.
    Scope:    BRD S1-W05
    """
    # The TC reading and its confirmation.
    reading, confirmation = tc_reading(trade), getattr(trade, "confirmation", None)
    # Confirmed or no TC: the trade's own columns are right.
    if reading is None or confirmation.status == ReviewStatus.CONFIRMED:
        # Nothing to add.
        return {}
    # Values read so far, on an unsaved copy.
    terms = terms_of(apply_values(unsaved_copy(trade), review.values_of(reading)))
    # Every term except the trade's own identity and dates.
    return {key: value for key, value in terms.items() if key not in OWN_KEYS}


def register_draft_terms() -> None:
    """Purpose:  Add the draft terms to every trade in the list.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-W05
    """
    # One list card builder.
    register_card(draft_card)
