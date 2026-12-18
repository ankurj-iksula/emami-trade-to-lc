"""Module: mailbox / trade links of emails and uploads.
Works out which trade an email or an uploaded file belongs to: the trade a user chose, else the
trade whose step record was made from the email's reading. Reads only; never changes a link.
Scope: SOW steps 1-5 (mail intake view, unlinked list), D12/D13 (manual upload)
"""

from apps.extraction.models import Extraction
from apps.trades.models import SalesContract, TradeConfirmation
from apps.vessels.models import VesselEvent, VesselNomination

# Step records that keep the reading they were made from, and the path to their trade.
LINKED_RECORDS = (
    (TradeConfirmation, "trade_id"),
    (SalesContract, "trade_id"),
    (VesselNomination, "trade_id"),
    (VesselEvent, "nomination__trade_id"),
)


def trade_by_reading(reading_ids: list[int]) -> dict[int, int]:
    """Purpose:  Map readings to the trade of the step record made from each.
    Inputs:   reading_ids - Extraction ids.
    Output:   {extraction id: trade id}.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-3
    """
    # One query per step table.
    pairs = [
        pair
        for model, trade_path in LINKED_RECORDS
        for pair in model.objects.filter(extraction_id__in=reading_ids).values_list(
            "extraction_id", trade_path
        )
    ]
    # Lookup.
    return dict(pairs)


def reading_trades(field: str, owner_ids: list[int]) -> dict[int, tuple[str, int | None]]:
    """Purpose:  The kind and linked trade of the newest reading of each email or file.
    Inputs:   field - "email_id" or "attachment_id"; owner_ids - email or attachment ids.
    Output:   {owner id: (document kind, trade id or None)}.
    Errors:   none.
    Security: field is one of two fixed names chosen by the caller, never user input.
    Scope:    SOW steps 1-5
    """
    # Readings, oldest first, so the newest wins below.
    rows = list(
        Extraction.objects.filter(**{f"{field}__in": owner_ids})
        .order_by("pk")
        .values_list("pk", field, "kind")
    )
    # Trades of those readings.
    trades = trade_by_reading([row[0] for row in rows])
    # Newest reading per owner.
    return {owner: (kind, trades.get(pk)) for pk, owner, kind in rows}
