"""Module: reports / screen views exported one by one.
Three exports the screens ask for that are not a report: one LC draft's MT 700 fields with their
values and sources, the LC lines of a trade, and the MIS measures card.
Scope: SOW step 6 automation line 6 (Excel export of any view); BRD S5-A05, S4-D01, S6-W05
"""

from apps.core.errors import NotFound, ValidationFailed
from apps.lc.fields import field_view
from apps.lc.models import LCApplication
from apps.lc.packs import base_of, is_cancelled
from apps.plan.lines import live_lines
from apps.reports.linetables import lines_table
from apps.reports.mis import all_rows
from apps.reports.misfilters import check_keys, text_filters, trade_number
from apps.reports.stats import UNLINKED_SCOPE, measures
from apps.trades.api import trades_for

# Column titles of one LC draft's fields.
PACK_COLUMNS = ["Trade ID", "TC number", "Tag", "Field", "Value", "Source"]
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
# Filter of the LC pack export to the column it looks in.
PACK_KEYS = {"lc": "pk", "line": "line_id", "bank": "bank_id"}


def number_of(filters: dict, key: str) -> int:
    """Purpose:  Read one required id from the export filters.
    Inputs:   filters - the export filters; key - "trade", "bank" or "lc".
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


def clean_pack(raw) -> dict[str, str]:
    """Purpose:  Check the filters of the LC pack export: the trade, and the LC, its line or its bank.
    Inputs:   raw - filters of the request.
    Output:   clean text filters; the trade as its number.
    Errors:   ValidationFailed for a filter the screen does not have.
    Security: OWASP A03 - fixed keys.
    Scope:    BRD S5-D03, S6-A06; decision D31
    """
    # Text filters.
    filters = text_filters(raw)
    # Only those of the screen.
    check_keys(filters, ("trade", "line", "lc", "bank"))
    # The number of the trade.
    return filters | ({"trade": trade_number(filters["trade"])} if "trade" in filters else {})


def pack_of(filters: dict, user) -> LCApplication:
    """Purpose:  The LC draft an export is about.
    Inputs:   filters - trade, and the LC, its line or its bank; user - who asks.
    Output:   the draft, a live one before a cancelled one, the newest first.
    Errors:   ValidationFailed without an id; NotFound when there is none.
    Security: OWASP A01 - only trades this user may see.
    Scope:    BRD S5-D03, S6-A06; decision D31
    """
    # LCs of a trade this user may see.
    apps = LCApplication.objects.filter(trade__in=trades_for(user), trade_id=number_of(filters, "trade"))
    # What the request names.
    named = PACK_KEYS.keys() & filters.keys() or {"bank"}
    # All of it.
    apps = apps.filter(**{PACK_KEYS[key]: number_of(filters, key) for key in named})
    # Live ones first, then the newest.
    found = sorted(apps.select_related("bank"), key=lambda app: (is_cancelled(app), -app.pk))
    # None.
    if not found:
        # Plain message.
        raise NotFound(code="EXPORT_NOT_FOUND", message="There is no such LC draft for this trade.")
    # The one to export.
    return found[0]


def pack_fields(filters: dict, user) -> tuple:
    """Purpose:  One LC draft's MT 700 fields with value and source, for Excel.
    Inputs:   filters - {"trade", "bank", "lc"}; user - who asks (the LC view right is checked by the
              caller).
    Output:   (title, columns, rows).
    Errors:   ValidationFailed for missing ids; NotFound for a trade the user cannot see or no draft.
    Security: OWASP A01 - only a trade visible to the user.
    Scope:    BRD S5-A05
    """
    # The draft.
    app = pack_of(filters, user)
    # Both trade numbers, on every row as in the other reports (Q-S1-F01-1).
    head = [app.trade_id, app.trade.tc_reference]
    # One row per field.
    rows = [
        [*head, field["tag"], field["label"], field["value"], field["source"]]
        for field in field_view(app, base_of(app))
    ]
    # Table.
    return f"LC pack {app.bank.name}", PACK_COLUMNS, rows


def allocation(filters: dict, _user) -> tuple:
    """Purpose:  The LC lines of a trade as a table, with their funding quotes (export "allocation").
    Inputs:   filters - checked filters with the trade; _user - unused.
    Output:   (title, columns, rows).
    Errors:   ValidationFailed when no trade is given.
    Security: Q-S6-A06-1 - only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-D01; decision D34
    """
    # Lines of the trade.
    return lines_table("LC lines", live_lines().filter(trade_id=number_of(filters, "trade")).order_by("pk"))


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
