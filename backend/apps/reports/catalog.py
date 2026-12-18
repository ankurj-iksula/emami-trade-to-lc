"""Module: reports / report catalogue and export views.
The agreed reports R1 to R12 (the proposal allows up to 12) and the screen views that can be exported
to Excel, each with its table builder, its filter check, the right needed to read it and whether it
can hold funding codes or confirmation costs.
Scope: BRD S6-A06, S6-A07, P-M22; defaults Q-S6-A06-1, Q-S6-A07-2, Q-P-M22-1
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.core.errors import NotFound
from apps.core.roles import Area, require_view
from apps.core.views import require_audit_view
from apps.reports import compare, mistables, screens, tables, view_exports
from apps.reports.mis import sees_costs
from apps.reports.misfilters import clean_filters
from apps.reports.plan_export import clean_plan, plan_lines, plan_viewer
from apps.trades.api import require_any_role


@dataclass(frozen=True)
class Entry:
    """A report or export view: its builder, its two checks and whether it can hold costs."""

    # Shown name.
    name: str
    # What the report holds (empty for export views).
    covers: str
    # builder(filters, user) -> (title, columns, rows).
    build: Callable
    # check(user) raises AccessDenied when the user may not read it.
    check: Callable
    # True when the file can hold funding codes or confirmation costs.
    costs: bool = False
    # clean(raw filters) -> checked filters; raises ValidationFailed for a filter it does not have.
    clean: Callable = clean_filters


def mis_viewer(user) -> None:
    """Purpose:  Refuse users without the MIS view right.
    Inputs:   user - the signed-in user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01.
    Scope:    BRD S6-A01
    """
    # MIS view right.
    require_view(user, Area.MIS)


def finance_viewer(user) -> None:
    """Purpose:  Refuse users without the financing view right.
    Inputs:   user - the signed-in user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01; Q-S6-A06-1.
    Scope:    BRD S4-D01, S6-A06
    """
    # Financing view right.
    require_view(user, Area.FINANCING)


def lc_viewer(user) -> None:
    """Purpose:  Refuse users without the LC view right.
    Inputs:   user - the signed-in user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01.
    Scope:    BRD S5-A01
    """
    # LC view right.
    require_view(user, Area.LC)


# The agreed reports (names and contents as listed on the Reports screen).
REPORTS = {
    "R1": Entry(
        "Trade confirmations register",
        "Every TC received, with how it was read, fields not found and fields edited.",
        tables.r1_confirmations,
        mis_viewer,
    ),
    "R2": Entry(
        "Sales contract reconciliation",
        "Every difference between TC and contract, with the decision and its reason.",
        tables.r2_reconciliation,
        mis_viewer,
    ),
    "R3": Entry(
        "Vessel compliance log",
        "Every nomination with its checklist lines and their results.",
        tables.r3_vessel_checks,
        mis_viewer,
    ),
    "R4": Entry(
        "Financing quotes",
        "The funding quote of every LC line: confirmation, interim, RA funding, validity and go-ahead.",
        tables.r4_quotes,
        finance_viewer,
        True,
    ),
    "R5": Entry(
        "LC register",
        "Every LC by bank, with amount, tenor and status.",
        mistables.r5_lcs,
        mis_viewer,
    ),
    "R6": Entry(
        "Supplier Performance Report",
        "LC count, total value, average confirmation cost, quantity discharged, on time "
        "and delayed, by supplier.",
        mistables.r6_suppliers,
        mis_viewer,
        True,
    ),
    "R7": Entry(
        "Bank-wise LC Distribution Report",
        "LC count, LC value and average confirmation cost by bank. Every bank is included.",
        mistables.r7_banks,
        mis_viewer,
        True,
    ),
    "R8": Entry(
        "Cycle time",
        "Hours from TC email to trade confirmed, and days from vessel approval to LC pack approved.",
        mistables.r8_cycle,
        mis_viewer,
    ),
    "R9": Entry(
        "Audit trail",
        "Every user action with time, user, trade and what was done.",
        tables.r9_audit,
        require_audit_view,
        True,
    ),
    "R10": Entry(
        "Edited fields",
        "Share of extracted fields that users edited, by document type and supplier.",
        tables.r10_edited,
        mis_viewer,
    ),
    "R11": Entry(
        "Consolidated view",
        "One row per bank tranche of every confirmed trade, with all dates from TC received to LC issued.",
        mistables.mis_rows,
        mis_viewer,
        True,
    ),
    "R12": Entry(
        "Supplier and bank comparison",
        "Every supplier side by side, and every bank side by side, on LC count, value and cost.",
        compare.r12_compare,
        mis_viewer,
        True,
    ),
}
# Screen views that can be exported to Excel.
VIEWS = {
    "trades": Entry("Trades", "", screens.trade_list, require_any_role, clean=screens.clean_trades),
    "plan": Entry("LC plan", "", plan_lines, plan_viewer, clean=clean_plan),
    "allocation": Entry("LC lines", "", view_exports.allocation, finance_viewer, True),
    "pack": Entry("LC pack", "", view_exports.pack_fields, lc_viewer, clean=view_exports.clean_pack),
    "lcs": Entry("LC register", "", screens.lc_register, lc_viewer, clean=screens.clean_lcs),
    "audit": Entry("Audit trail", "", screens.audit_log, require_audit_view, True, screens.clean_audit),
    "mis": Entry("MIS", "", mistables.mis_rows, mis_viewer, True),
    "mis-suppliers": Entry("Supplier performance", "", mistables.r6_suppliers, mis_viewer, True),
    "mis-banks": Entry("Bank-wise LC distribution", "", mistables.r7_banks, mis_viewer, True),
    "mis-compare": Entry("Compare", "", compare.compare_table, mis_viewer, True, compare.clean_compare),
    "mis-measures": Entry("MIS measures", "", view_exports.measures_table, mis_viewer),
}


def entry_of(book: dict, key: str) -> Entry:
    """Purpose:  Find a report or view by its id.
    Inputs:   book - REPORTS or VIEWS; key - id from the URL.
    Output:   the Entry.
    Errors:   NotFound for an unknown id.
    Security: OWASP A01 - fixed list.
    Scope:    BRD S6-A06, S6-A07
    """
    # Known ids only.
    if key not in book:
        # Plain message.
        raise NotFound(code="REPORT_NOT_FOUND", message="The report was not found.")
    # Entry.
    return book[key]


def restricted(entry: Entry, user) -> bool:
    """Purpose:  Say whether a file of this entry holds funding codes or confirmation costs.
    Inputs:   entry - the report or view; user - who asks (None for a schedule).
    Output:   True when the entry can hold costs and the costs are shown to this user.
    Errors:   none.
    Security: Q-S6-A06-1 - restricted files are served to financing viewers only.
    Scope:    BRD S6-A06
    """
    # Costs in the file.
    return entry.costs and sees_costs(user)
