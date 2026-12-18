"""Module: reports / extracted fields that users edited.
Counts the fields the system read from documents and how many of them users changed, for the edited
share on the MIS screen and for report R10. Every document of a trade counts: the trade
confirmation, the sales contract, the vessel nominations and the bank quotes.
Scope: BRD S6-W05; default Q-S6-W05-1
"""

from collections import Counter

from apps.extraction.models import ExtractedField
from apps.financing.models import BankQuote
from apps.financing.terms import FROM_READING, FROM_SCREEN
from apps.trades.models import SalesContract, TradeConfirmation
from apps.vessels.models import VesselNomination

# Step record that keeps a reading, its document name, and the path to its trade id.
SOURCES = (
    (TradeConfirmation, "Trade confirmation", "trade_id"),
    (SalesContract, "Sales contract", "trade_id"),
    (VesselNomination, "Vessel nomination", "trade_id"),
    (BankQuote, "Bank quote", "allocation__request__trade_id"),
)
# Quote columns read from a bank's reply.
READ_COLUMNS = frozenset(column for column, _read in FROM_READING.values())
# Their screen keys; a remark is typed, never read.
QUOTE_KEYS = frozenset(key for key, (column, _read) in FROM_SCREEN.items() if column in READ_COLUMNS)


def readings_of(trade_ids) -> dict[int, tuple[str, int]]:
    """Purpose:  Every reading of the documents of some trades.
    Inputs:   trade_ids - trade ids, or a queryset of them.
    Output:   {extraction id: (document name, trade id)}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # One query per step table; a record typed by hand has no reading.
    return {
        reading: (label, trade_id)
        for model, label, path in SOURCES
        for reading, trade_id in model.objects.filter(
            **{f"{path}__in": trade_ids}, extraction__isnull=False
        ).values_list("extraction_id", path)
    }


def quote_edits(readings) -> Counter:
    """Purpose:  How many values Treasury changed on each bank quote (kept on the quote, not the reading).
    Inputs:   readings - extraction ids.
    Output:   {extraction id: number of read values changed}.
    Errors:   none.
    Security: counts only, never a value.
    Scope:    BRD S4-A06, S6-W05
    """
    # Quotes made from these readings.
    quotes = BankQuote.objects.filter(extraction_id__in=readings).values_list("extraction_id", "edits")
    # Read values only; a typed remark was never read.
    return Counter({reading: len(QUOTE_KEYS & set(edits)) for reading, edits in quotes})


def field_counts(trade_ids) -> list[tuple[str, int, int, int]]:
    """Purpose:  Fields read and fields edited, per document of some trades.
    Inputs:   trade_ids - trade ids, or a queryset of them.
    Output:   list of (document name, trade id, fields read, fields edited).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # Documents.
    readings = readings_of(trade_ids)
    # Fields read, and edits kept on the quotes.
    total, edited = Counter(), quote_edits(list(readings))
    # Each field once.
    for reading, value in ExtractedField.objects.filter(extraction_id__in=list(readings)).values_list(
        "extraction_id", "edited_value"
    ):
        # Read.
        total[reading] += 1
        # Edited in review.
        edited[reading] += bool(value)
    # One line per document with fields.
    return [(*readings[reading], count, edited[reading]) for reading, count in total.items()]


def edited_share(trade_ids) -> float | None:
    """Purpose:  Share of extracted fields that users edited, in percent.
    Inputs:   trade_ids - trade ids.
    Output:   the percent, or None when no field was read.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05 (share of fields edited); default Q-S6-W05-1
    """
    # Counts per document.
    counts = field_counts(trade_ids)
    # Fields read.
    total = sum(read for _label, _trade, read, _edited in counts)
    # Percent edited.
    return round(100 * sum(row[3] for row in counts) / total, 1) if total else None
