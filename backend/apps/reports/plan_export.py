"""Module: reports / Excel export of the LC plan screen.
The lines the screen shows, with its status, bank and search filter. Rates of the banks are not in it.
Scope: BRD S6-A06; decision D31
"""

from apps.core.errors import ValidationFailed
from apps.core.roles import Area, require_view
from apps.core.values import as_number
from apps.plan.fields import payment_text, vessel_name
from apps.plan.lines import State, is_locked, live_lines, missing_of, state_of, supplier_of
from apps.plan.models import LCLine
from apps.plan.money import rate_of, value_of
from apps.reports.misfilters import check_keys, has_text, text_filters

# Status filter of the screen, with the states it holds.
GROUPS = {
    # Free lines.
    "free": {State.FREE},
    # Before the go-ahead.
    "quote": {State.MISSING, State.QUOTE, State.GO_AHEAD},
    # With the go-ahead.
    "ready": {State.READY},
    # At the bank.
    "given": {State.GIVEN, State.ISSUED},
    # No LC needed.
    "cad": {State.CAD},
}
# Status in the words of the screen.
STATUS = {
    State.FREE: "Not linked",
    State.MISSING: "Waiting for more details",
    State.QUOTE: "Waiting for finance quote",
    State.GO_AHEAD: "Needs finance go-ahead",
    State.READY: "Ready for LC",
    State.GIVEN: "Given to bank",
    State.ISSUED: "LC issued",
    State.CAD: "No LC needed",
}
# Column titles.
PLAN_COLUMNS = [
    "LC line",
    "LC date",
    "LC bank",
    "Supplier",
    "Vessel",
    "Commodity",
    "Quantity (MT)",
    "Rate per MT",
    "Value",
    "Currency",
    "Payment",
    "Trade",
    "Status",
    "Still needed",
    "Locked",
    "Changed by",
]


def plan_viewer(user) -> None:
    """Purpose:  Refuse users without the view right on the LC plan.
    Inputs:   user - the signed-in user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - the same right as the screen.
    Scope:    BRD S6-A06; decision D31
    """
    # One rule.
    require_view(user, Area.LC_PLAN)


def clean_plan(raw) -> dict[str, str]:
    """Purpose:  Check the filters of the plan export.
    Inputs:   raw - group, bank and q, each optional.
    Output:   the filters.
    Errors:   ValidationFailed for another filter or an unknown status.
    Security: OWASP A03 - fixed keys.
    Scope:    BRD S6-A06; decision D31
    """
    # As text.
    filters = text_filters(raw)
    # Those of the screen.
    check_keys(filters, ("group", "bank", "q"))
    # Known status.
    if filters.get("group", "free") not in GROUPS:
        # Plain message.
        raise ValidationFailed(code="EXPORT_FILTER", message="Use only the filters on the screen.")
    # Clean.
    return filters


def names_of(line: LCLine) -> list[str]:
    """Purpose:  Bank, supplier and vessel of a line as the screen shows them.
    Inputs:   line.
    Output:   three texts, the master's name before that of the plan.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06; decision D31
    """
    # Names.
    return [
        str(line.bank or line.bank_text),
        str(supplier_of(line) or line.supplier_text),
        vessel_name(line),
    ]


def is_shown(line: LCLine, filters: dict[str, str]) -> bool:
    """Purpose:  Test one line against the filters of the screen.
    Inputs:   line; filters - from clean_plan.
    Output:   True when every filter matches.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06; decision D31
    """
    # Status.
    in_group = state_of(line) in GROUPS.get(filters.get("group"), STATUS)
    # The bank by its id, or by its name in the plan.
    bank = str(line.bank_id or line.bank_text)
    # What the search looks in.
    text = " ".join([str(line), str(line.trade or ""), *names_of(line)])
    # All three.
    return in_group and filters.get("bank", bank) == bank and has_text(filters.get("q", "").strip(), text)


def plan_row(line: LCLine) -> list:
    """Purpose:  One line of the plan for Excel.
    Inputs:   line.
    Output:   cells in the order of PLAN_COLUMNS.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06; decision D31
    """
    # Bank, supplier and vessel.
    bank, supplier, vessel = names_of(line)
    # Cells.
    return [
        str(line),
        line.lc_date,
        bank,
        supplier,
        vessel,
        str(line.commodity or line.commodity_text),
        as_number(line.quantity_mt),
        as_number(rate_of(line)),
        as_number(value_of(line)),
        line.currency,
        payment_text(line),
        str(line.trade or ""),
        STATUS[state_of(line)],
        ", ".join(missing_of(line)),
        "Yes" if is_locked(line) else "No",
        line.changed_by if line.touched else "",
    ]


def plan_lines(filters: dict[str, str], _user) -> tuple:
    """Purpose:  The LC plan as on screen (export "plan").
    Inputs:   filters - from clean_plan; _user - unused (the catalogue checks the right).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: no rate of a bank is in this export.
    Scope:    BRD S6-A06; decision D31
    """
    # In the order of the screen.
    lines = live_lines()
    # Table.
    return "LC plan", PLAN_COLUMNS, [plan_row(line) for line in lines if is_shown(line, filters)]
