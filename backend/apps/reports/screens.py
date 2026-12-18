"""Module: reports / Excel exports of the list screens.
The trades list, the LC register and the audit log, exported with exactly the filters their screens
have and giving the rows the screen shows. Each export has its own filter check; an unknown filter is
refused with a plain message.
Scope: SOW step 6 automation line 6 (Excel export of any view); BRD S6-A06; default Q-S6-A06-1
"""

from datetime import datetime

from apps.core import auditlog
from apps.core.errors import ValidationFailed
from apps.lc.models import LCApplication
from apps.lc.packs import flags_of, shown_state
from apps.lc.views import MAX_ROWS
from apps.masters.models import Supplier
from apps.masters.shapes import bank_short
from apps.reports.misfilters import check_keys, has_text, text_filters
from apps.reports.mistables import R5_COLUMNS, r5_row, yes_no
from apps.reports.tables import tc_numbers
from apps.reports.tranches import LC_STATUS
from apps.trades.api import trades_for
from apps.trades.detail import base_card
from apps.trades.draft_terms import draft_card

# Trades the list screen shows at most (apps/trades/api.py trade_list).
TRADES_MAX = 500
# Filters of each screen.
TRADE_KEYS, LC_KEYS = ("step", "supplier", "view", "q"), ("status", "bank", "supplier", "q")
# Values the fixed lists of the screens can have.
LISTS = {
    "step": set("12345"),
    "view": {"open", "mine", "waiting"},
    "status": set(LC_STATUS.values()),
    "edits": {"edits"},
}
# Column titles of the trade list export.
TRADE_COLUMNS = [
    "Trade ID",
    "TC number",
    "Contract number",
    "Supplier",
    "In supplier master",
    "Commodity",
    "Quantity (MT)",
    "Price (USD per MT)",
    "Stage",
]
# List values of those columns.
TRADE_CELLS = ("id", "tc", "contractNo", "name", "known", "commodity", "qty", "price", "stage")
# Column titles of the audit log export, as on the screen, then the TC number of a trade (Q-S1-F01-1).
AUDIT_COLUMNS = ["Time", "Who", "What", "Field", "Old value", "New value", "Reference", "TC number"]
# Row values of those columns after the time.
AUDIT_CELLS = ("who", "what", "field", "from", "to", "ref")


def screen_filters(raw, keys: tuple) -> dict[str, str]:
    """Purpose:  Check the filters of one list screen.
    Inputs:   raw - the filters sent; keys - the filters that screen has.
    Output:   {key: value} without empty values.
    Errors:   ValidationFailed for an unknown key, a long value or a value not in its list.
    Security: OWASP A03 - fixed keys, sizes and lists.
    Scope:    BRD S6-A06
    """
    # Text values only, empty ones dropped.
    filters = text_filters(raw)
    # Known keys and short values.
    check_keys(filters, keys)
    # Listed values.
    if any(value not in LISTS.get(key, {value}) for key, value in filters.items()):
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message="Use only the filters on the screen.")
    # Checked.
    return filters


def clean_trades(raw) -> dict[str, str]:
    """Purpose:  Check the filters of the trades list: step, supplier, view and search.
    Inputs:   raw - the filters sent.
    Output:   the checked filters.
    Errors:   ValidationFailed.
    Security: see screen_filters.
    Scope:    BRD S6-A06
    """
    # Its four filters.
    return screen_filters(raw, TRADE_KEYS)


def clean_lcs(raw) -> dict[str, str]:
    """Purpose:  Check the filters of the LC register: status, bank, supplier and search.
    Inputs:   raw - the filters sent.
    Output:   the checked filters.
    Errors:   ValidationFailed.
    Security: see screen_filters.
    Scope:    BRD S6-A06
    """
    # Its four filters.
    return screen_filters(raw, LC_KEYS)


def clean_audit(raw) -> dict[str, str]:
    """Purpose:  Check the filters of the audit log: person, area, kind and search.
    Inputs:   raw - the filters sent.
    Output:   the checked filters.
    Errors:   ValidationFailed.
    Security: see screen_filters.
    Scope:    BRD S6-A06
    """
    # Its four filters.
    return screen_filters(raw, tuple(auditlog.TESTS))


def trade_text(card: dict) -> str:
    """Purpose:  The text the trades search box looks in.
    Inputs:   card - the trade's list values, with "name" for the supplier.
    Output:   id, TC number, contract number, supplier and broker, separated by spaces.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Same order as the screen.
    return " ".join([f"T-{card['id']}", card["tc"], card["contractNo"], card["name"], card["broker"]])


# Filter of the trades list to its test(card, value).
TRADE_TESTS = {
    "step": lambda card, value: str(card["current"]) == value,
    "supplier": lambda card, value: card["supplier"] == value,
    "view": lambda card, value: {
        "mine": card["needsMe"],
        "waiting": card["status"][card["current"]] == "waiting",
    }.get(value, True),
    "q": lambda card, value: has_text(value, trade_text(card)),
}


def trade_cards(user) -> list[dict]:
    """Purpose:  The trades on the list screen with the values its filters and columns use.
    Inputs:   user - who asks.
    Output:   list values per trade, newest first, plus "name" and "known" for the supplier and "stage".
    Errors:   AccessDenied for a user with no role.
    Security: OWASP A01 - only trades the user may see.
    Scope:    BRD S6-A06; BRD S1-W05 (values of the TC until it is confirmed)
    """
    # Supplier names by id text.
    names = {str(pk): name for pk, name in Supplier.objects.values_list("pk", "name")}
    # Same trades and order as the list.
    trades = trades_for(user).select_related("confirmation__extraction").order_by("-created_at", "-pk")
    # The trade's own values, then those of a TC still in review.
    cards = [
        base_card(trade, user) | draft_card(trade) | {"stage": trade.get_stage_display()}
        for trade in trades[:TRADES_MAX]
    ]
    # With the supplier's name, and whether it is in the master.
    return [
        card | {"name": names.get(card["supplier"], card["supplier"]), "known": card["supplier"] in names}
        for card in cards
    ]


def trade_matches(card: dict, filters: dict) -> bool:
    """Purpose:  Test one trade against the list's filters.
    Inputs:   card - from trade_cards; filters - from clean_trades.
    Output:   True when every filter matches.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # All filters together.
    return all(TRADE_TESTS[key](card, value) for key, value in filters.items())


def trade_list(filters: dict, user) -> tuple:
    """Purpose:  The trades list as on screen (export "trades"), newest first.
    Inputs:   filters - from clean_trades; user - who asks.
    Output:   (title, columns, rows).
    Errors:   AccessDenied for a user with no role.
    Security: OWASP A01 - see trade_cards; no funding code or confirmation cost.
    Scope:    BRD S6-A06 (Excel export of any view)
    """
    # Trades that pass every filter.
    cards = [card for card in trade_cards(user) if trade_matches(card, filters)]
    # One row each, the flag as Yes or No.
    return "Trades", TRADE_COLUMNS, [[yes_no(card[key]) for key in TRADE_CELLS] for card in cards]


def supplier_short(trade) -> str:
    """Purpose:  The short supplier name the LC register shows.
    Inputs:   trade - the trade with its supplier joined.
    Output:   the stored short name, else the first word of the name; the written name when the seller
              is not in the master.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-D04
    """
    # Not in the master.
    if trade.supplier is None:
        # As written.
        return trade.seller_name
    # As on screen (apps/masters/shapes.py supplier_view).
    return trade.supplier.short_name or trade.supplier.name.split()[0]


def lc_text(lc: LCApplication) -> str:
    """Purpose:  The text the LC register's search box looks in.
    Inputs:   lc - the LC with its trade, supplier and bank.
    Output:   LC number, supplier, bank, commodity, trade and vessel, separated by spaces.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Same order as the screen.
    return " ".join(
        [
            lc.lc_number,
            supplier_short(lc.trade),
            bank_short(lc.bank),
            lc.trade.commodity,
            f"T-{lc.trade_id}",
            lc.vessel_name,
        ]
    )


def lc_matches(lc: LCApplication, filters: dict) -> bool:
    """Purpose:  Test one LC against the register's filters.
    Inputs:   lc - the LC with its trade, supplier and bank; filters - from clean_lcs.
    Output:   True when every filter matches.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # The values the screen compares.
    shown = {
        "status": shown_state(lc).label,
        "bank": str(lc.bank_id),
        "supplier": str(lc.trade.supplier_id or lc.trade.seller_name),
    }
    # Those filters exactly.
    same = all(filters.get(key, value) == value for key, value in shown.items())
    # And the search text, trimmed as on screen.
    return same and has_text(filters.get("q", "").strip(), lc_text(lc))


def lc_row(lc: LCApplication) -> list:
    """Purpose:  One LC as the register screen shows it.
    Inputs:   lc - the LC with its bank.
    Output:   the R5 cells with one of the five statuses, plus "On hold", "Cancelled" or "".
    Errors:   none.
    Security: none.
    Scope:    BRD S6-D04, S6-A06; default Q13
    """
    # A draft on hold or cancelled is a draft with a note.
    flags = flags_of(lc)
    # The note in words.
    note = "On hold" if flags["onHold"] else "Cancelled" if flags["cancelled"] else ""
    # The same cells as the report, with the status of the screen.
    cells = dict(zip(R5_COLUMNS, r5_row(lc), strict=True)) | {"Status": shown_state(lc).label}
    # In column order.
    return [*cells.values(), note]


def lc_register(filters: dict, _user) -> tuple:
    """Purpose:  The LC register as on screen (export "lcs"), newest first.
    Inputs:   filters - from clean_lcs; _user - unused (the catalogue checks the LC view right).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: no funding code or confirmation cost in this export.
    Scope:    BRD S6-D04, S6-A06
    """
    # Same LCs and order as the screen.
    lcs = LCApplication.objects.select_related("trade__supplier", "bank")
    # One row each.
    data = [lc_row(lc) for lc in lcs.order_by("-created_at", "-pk")[:MAX_ROWS] if lc_matches(lc, filters)]
    # Table.
    return "LC register", [*R5_COLUMNS, "Note"], data


def audit_log(filters: dict, user) -> tuple:
    """Purpose:  The audit log as on screen (export "audit"), newest first.
    Inputs:   filters - from clean_audit; user - who asks.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: OWASP A01 - Audit role and administrators only (checked by the catalogue); quote values
              only for financing viewers (Q-S6-A06-1).
    Scope:    BRD S6-F17, S6-A06
    """
    # TC number by the way the screen writes a trade.
    numbers = {f"T-{pk}": number for pk, number in tc_numbers().items()}
    # Rows of the screen; the time as a real time for Excel.
    data = [
        [datetime.fromisoformat(row["t"]), *map(row.get, AUDIT_CELLS), numbers.get(row["ref"], "")]
        for row in auditlog.filtered_rows(filters, user)
    ]
    # Table.
    return "Audit trail", AUDIT_COLUMNS, data
