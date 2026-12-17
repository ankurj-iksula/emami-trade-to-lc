"""Module: trades / copy confirmed values onto the trade.
Maps each extracted field key to the trade column it fills, with the parser it needs. Changing
which document value fills which trade column is a change to FIELD_MAP only.
Scope: SOW steps 1-2 (confirmed details available for further processing)
"""

from apps.masters.models import Supplier
from apps.trades.models import Trade
from apps.trades.values import currency_of, date_window, first_number

# Text fields copied as they are: extracted key -> trade column.
TEXT_FIELDS = {
    "seller": "seller_name",
    "broker": "broker_name",
    "commodity": "commodity",
    "tolerance": "tolerance",
    "basis": "basis",
    "origin": "origin",
    "load_port": "load_port",
    "discharge_port": "discharge_port",
    "payment_terms": "payment_terms",
    "quality_spec": "quality_spec",
}
# Trade columns limited in length, so long document text is cut, never refused.
COLUMN_LIMITS = {"seller_name": 200, "broker_name": 200, "commodity": 200, "tolerance": 80, "basis": 120}


def copy_text(trade: Trade, values: dict[str, str]) -> None:
    """Purpose:  Copy plain text values onto the trade.
    Inputs:   trade - the trade; values - confirmed values by key.
    Output:   none; the trade is changed in memory.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Each mapped key that has a value.
    for key, column in TEXT_FIELDS.items():
        # Skip absent values so an earlier step's value stays.
        if values.get(key):
            # Cut to the column size.
            setattr(trade, column, values[key][: COLUMN_LIMITS.get(column, 200)])


def copy_numbers(trade: Trade, values: dict[str, str]) -> None:
    """Purpose:  Copy quantity, price, currency and shipment window onto the trade.
    Inputs:   trade - the trade; values - confirmed values by key.
    Output:   none; the trade is changed in memory.
    Errors:   none; unreadable values leave the column as it was.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Quantity in MT.
    trade.quantity_mt = first_number(values.get("quantity", "")) or trade.quantity_mt
    # Price per MT.
    trade.price_per_mt = first_number(values.get("price", "")) or trade.price_per_mt
    # Currency written with the price.
    trade.currency = currency_of(values.get("price", ""), trade.currency)
    # Shipment window.
    window = date_window(values.get("shipment_window", ""))
    # Keep the old window when the new one is unreadable.
    trade.shipment_from, trade.shipment_to = window if window[0] else (trade.shipment_from, trade.shipment_to)


def match_supplier(name: str) -> Supplier | None:
    """Purpose:  Find the supplier master row for a seller name.
    Inputs:   name - seller name as written.
    Output:   the active supplier whose name starts the same way, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2, 5 (supplier-specific clauses)
    """
    # First two words are enough to tell suppliers apart ("ADM International").
    start = " ".join(name.split()[:2])
    # Case-insensitive prefix match on active suppliers.
    return Supplier.objects.filter(is_active=True, name__istartswith=start).first() if start else None


def apply_values(trade: Trade, values: dict[str, str]) -> Trade:
    """Purpose:  Copy every confirmed value onto the trade and link the supplier.
    Inputs:   trade - the trade; values - confirmed values by key.
    Output:   the trade, not yet saved.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Text columns.
    copy_text(trade, values)
    # Number and date columns.
    copy_numbers(trade, values)
    # Supplier link when not set yet.
    trade.supplier = trade.supplier or match_supplier(trade.seller_name)
    # Changed trade.
    return trade
