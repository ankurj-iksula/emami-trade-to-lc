"""Module: reports / screen views exported one by one.
Three exports the screens ask for that are not a report: one LC draft's MT 700 fields with their
values and sources, the side-by-side compare of the suppliers or banks a user picked on the MIS
screen, and the MIS measures card.
Scope: SOW step 6 automation line 6 (Excel export of any view); BRD S5-A05, S6-F12
"""

from apps.core.errors import NotFound, ValidationFailed
from apps.lc.fields import field_view
from apps.lc.models import LCApplication
from apps.lc.packs import base_of
from apps.masters.models import Bank, Supplier
from apps.reports.mis import all_rows
from apps.reports.mistables import r6_suppliers, r7_banks
from apps.reports.stats import measures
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
    "unlinkedEmails": "Emails not linked to a trade",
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


def picked_names(kind: str, text) -> set[str]:
    """Purpose:  The names of the suppliers or banks a user picked to compare.
    Inputs:   kind - "suppliers" or "banks"; text - ids, comma-separated.
    Output:   their master names.
    Errors:   none; ids that are not numbers are left out.
    Security: OWASP A03 - digits only.
    Scope:    BRD S6-F12
    """
    # Number ids only.
    ids = [int(part) for part in str(text or "").split(",") if part.strip().isdigit()]
    # Master of the kind.
    model = Bank if kind == "banks" else Supplier
    # Names.
    return set(model.objects.filter(pk__in=ids).values_list("name", flat=True))


def compare_table(filters: dict, user) -> tuple:
    """Purpose:  The picked suppliers or banks side by side, with the MIS filters applied.
    Inputs:   filters - MIS filters plus "kind" and "pick"; user - who asks.
    Output:   (title, columns, rows): the supplier or bank table, picked rows only.
    Errors:   none.
    Security: costs follow the same rule as the MIS (financing viewers only).
    Scope:    BRD S6-F12
    """
    # Supplier or bank statistics.
    title, columns, rows = (r7_banks if filters.get("kind") == "banks" else r6_suppliers)(filters, user)
    # Picked names.
    names = picked_names(str(filters.get("kind", "")), filters.get("pick"))
    # Picked rows only.
    return f"Compare: {title}", columns, [row for row in rows if row[0] in names]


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
