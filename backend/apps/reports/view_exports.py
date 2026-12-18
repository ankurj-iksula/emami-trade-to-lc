"""Module: reports / screen views exported one by one.
Three exports the screens ask for that are not a report: one LC draft's MT 700 fields with their
values and sources, the bank allocation of a trade, and the MIS measures card.
Scope: SOW step 6 automation line 6 (Excel export of any view); BRD S5-A05, S4-D01, S6-W05
"""

from apps.core.errors import NotFound, ValidationFailed
from apps.financing.models import BankAllocation
from apps.lc.fields import field_view
from apps.lc.models import LCApplication
from apps.lc.packs import base_of
from apps.reports.mis import all_rows
from apps.reports.stats import UNLINKED_SCOPE, measures
from apps.reports.values import related
from apps.trades.api import trades_for

# Column titles of one LC draft's fields.
PACK_COLUMNS = ["Tag", "Field", "Value", "Source"]
# Column titles of the measures card.
MEASURE_COLUMNS = ["Measure", "Value"]
# Measure key and its name as the MIS screen shows it, with the unit.
MEASURE_NAMES = {
    "tcToConfirmedHours": "Time from TC email to trade confirmed, average (hours)",
    "vesselToLcApprovedDays": "Time from vessel approved to LC draft approved, average (days)",
    "editedSharePct": "Share of extracted fields that users edited (percent)",
    "variancesPerTrade": "Differences between TC and contract, per trade",
    "unlinkedEmails": f"Emails not linked to a trade ({UNLINKED_SCOPE})",
}
# Cell text of a measure with no data, as on the screen.
NO_DATA = "No data yet"


def number_of(filters: dict, key: str) -> int:
    """Purpose:  Read one required id from the export filters.
    Inputs:   filters - the export filters; key - "trade" or "bank".
    Output:   the id.
    Errors:   ValidationFailed when it is missing or not a number.
    Security: OWASP A03 - digits only.
    Scope:    BRD S5-A05
    """
    # Text as sent.
    text = str(filters.get(key, ""))
    # Digits only.
    if not text.isdigit():
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message=f"Choose the {key} to export.")
    # Id.
    return int(text)


def pack_fields(filters: dict, user) -> tuple:
    """Purpose:  One LC draft's MT 700 fields with value and source, for Excel.
    Inputs:   filters - {"trade", "bank"}; user - who asks (the LC view right is checked by the caller).
    Output:   (title, columns, rows).
    Errors:   ValidationFailed for missing ids; NotFound for a trade the user cannot see or no draft.
    Security: OWASP A01 - only a trade visible to the user.
    Scope:    BRD S5-A05
    """
    # The draft of that bank on a trade the user can see.
    app = (
        LCApplication.objects.filter(
            trade__in=trades_for(user),
            trade_id=number_of(filters, "trade"),
            bank_id=number_of(filters, "bank"),
        )
        .select_related("bank")
        .order_by("-pk")
        .first()
    )
    # None.
    if app is None:
        # Same answer as a missing view.
        raise NotFound(code="EXPORT_NOT_FOUND", message="There is no LC draft for this trade and bank.")
    # One row per field.
    rows = [[f["tag"], f["label"], f["value"], f["source"]] for f in field_view(app, base_of(app))]
    # Table.
    return f"LC pack {app.bank.name}", PACK_COLUMNS, rows


def allocation(filters: dict, _user) -> tuple:
    """Purpose:  Step 4 allocation as a table: banks, quantities and the quoted terms.
    Inputs:   filters - checked filters with the trade; _user - unused.
    Output:   (title, columns, rows).
    Errors:   ValidationFailed when no trade is given.
    Security: Q-S6-A06-1 - only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-D01
    """
    # Active bank lines of the trade on screen, with their quotes.
    lines = BankAllocation.objects.filter(active=True, request__trade_id=number_of(filters, "trade"))
    # Table.
    columns = [
        "Trade ID",
        "Bank",
        "Allocated (MT)",
        "Funding code",
        "Confirmation cost (% per year)",
        "Tenor (days)",
        "Margin (%)",
        "Quote status",
    ]
    # Rows (no quote yet: empty terms).
    data = [
        [x.request.trade_id, str(x.bank), x.allocated_mt, *quote_terms(related(x, "quote"))]
        for x in lines.select_related("bank", "request", "quote").order_by("pk")
    ]
    # Report.
    return "Allocation", columns, data


def quote_terms(quote) -> list:
    """Purpose:  The quoted terms of one bank line, or empty cells.
    Inputs:   quote - BankQuote or None.
    Output:   [funding code, cost, tenor, margin, status].
    Errors:   none.
    Security: none.
    Scope:    BRD S4-D01
    """
    # No quote yet.
    if quote is None:
        # Empty cells.
        return ["", None, None, None, "No quote yet"]
    # Terms.
    return [
        quote.funding_code,
        quote.confirmation_cost_pct,
        quote.tenor_days,
        quote.margin_pct,
        quote.get_status_display(),
    ]


def measures_table(filters: dict, _user) -> tuple:
    """Purpose:  The MIS measures card as a table (export "mis-measures"), with the MIS filters applied.
    Inputs:   filters - checked MIS filters; _user - unused (no measure is a cost).
    Output:   (title, columns, rows): one row per measure, its value as the screen shows it.
    Errors:   none.
    Security: none beyond the caller's MIS view check; no funding code or confirmation cost.
    Scope:    BRD S6-W05; SOW step 6 automation line 6 (Excel export of any view)
    """
    # The five measures of the filtered rows, already rounded as on the screen.
    found = measures(all_rows(filters))
    # One row per measure; no data reads as on the screen.
    rows = [[name, NO_DATA if found[key] is None else found[key]] for key, name in MEASURE_NAMES.items()]
    # Table.
    return "MIS measures", MEASURE_COLUMNS, rows
