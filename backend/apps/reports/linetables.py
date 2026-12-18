"""Module: reports / tables of the LC lines and their funding quotes.
Scope: BRD S4-D01, S4-A04, S4-A05; decision D34
"""

from apps.core.names import display_name
from apps.core.values import as_number
from apps.financing.parts import PARTS
from apps.plan.fields import payment_text, vessel_name
from apps.plan.lines import live_lines
from apps.plan.money import rate_of
from apps.reports.values import related

# Columns of one line, then of its quote.
LINE_COLUMNS = [
    "Trade ID",
    "TC number",
    "LC line",
    "Vessel",
    "Bank",
    "Quantity (MT)",
    "Rate per MT",
    "LC date",
    "Payment",
]
# The quote of a line.
QUOTE_COLUMNS = [
    *(f"{name}, {what}" for name in PARTS.values() for what in ("bank", "rate")),
    "Valid until",
    "Funding code",
    "Go-ahead on",
    "Go-ahead by",
]


def line_cells(line) -> list:
    """Purpose:  The cells of one LC line.
    Inputs:   line - the line.
    Output:   the cells, in LINE_COLUMNS order.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-D01
    """
    # Cells.
    return [
        line.trade_id,
        line.trade.tc_reference,
        str(line),
        vessel_name(line),
        str(line.bank or line.bank_text),
        line.quantity_mt,
        as_number(rate_of(line)),
        line.lc_date,
        payment_text(line),
    ]


def quote_cells(line) -> list:
    """Purpose:  The cells of the funding quote of a line.
    Inputs:   line - the line.
    Output:   the cells, in QUOTE_COLUMNS order; empty without a quote.
    Errors:   none.
    Security: only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-A04; decision D34
    """
    # The quote.
    quote = related(line, "quote")
    # None yet.
    if quote is None:
        # Empty cells.
        return [None] * len(QUOTE_COLUMNS)
    # Bank and rate of each part.
    parts = [quote.parts.get(key, {}).get(what) for key in PARTS for what in ("bank", "rate")]
    # With its dates.
    return [*parts, quote.valid_until, quote.funding_code, quote.go_ahead_at, display_name(quote.go_ahead_by)]


def lines_table(title: str, lines) -> tuple:
    """Purpose:  Lines and their quotes as a table.
    Inputs:   title - sheet title; lines - the lines, all linked to a trade.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-D01, S4-A04
    """
    # One row for each line.
    return title, LINE_COLUMNS + QUOTE_COLUMNS, [line_cells(line) + quote_cells(line) for line in lines]


def quoted_lines():
    """Purpose:  The lines that have a funding quote.
    Inputs:   none.
    Output:   queryset, newest first.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A04
    """
    # Linked lines with a quote.
    return live_lines().filter(trade__isnull=False, quote__isnull=False).order_by("-pk")
