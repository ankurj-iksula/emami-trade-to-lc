"""Module: reports / report catalogue and export views.
The agreed reports R1 to R10 and the screen views that can be exported to Excel, each with its table
builder, the right needed to read it and whether it can hold funding codes or confirmation costs.
Scope: BRD S6-A06, S6-A07; defaults Q-S6-A06-1, Q-S6-A07-2
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.core.errors import NotFound
from apps.core.roles import Area, require_view
from apps.core.views import require_audit_view
from apps.financing.models import BankAllocation
from apps.reports import mistables, tables, view_exports
from apps.reports.mis import sees_costs
from apps.reports.tables import scoped
from apps.reports.values import related


@dataclass(frozen=True)
class Entry:
    """A report or export view: its builder, its right check and whether it can hold costs."""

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


def allocation(filters: dict, user) -> tuple:
    """Purpose:  Step 4 allocation as a table: banks, quantities and the quoted terms.
    Inputs:   filters - checked filters (usually one trade); user - who asks.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: Q-S6-A06-1 - only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-D01
    """
    # Active bank lines with their quotes.
    lines = (
        BankAllocation.objects.filter(active=True).select_related("bank", "request", "quote").order_by("pk")
    )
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
        for x in scoped(lines, "request__trade_id", filters)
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
        "Every quote received, by bank, with funding code, confirmation cost, tenor and margin.",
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
    ),
    "R10": Entry(
        "Edited fields",
        "Share of extracted fields that users edited, by document type and supplier.",
        tables.r10_edited,
        mis_viewer,
    ),
}
# Screen views that can be exported to Excel.
VIEWS = {
    "trades": Entry("Trades", "", mistables.trade_list, mis_viewer),
    "allocation": Entry("Allocation", "", allocation, finance_viewer, True),
    "pack": Entry("LC pack", "", view_exports.pack_fields, lc_viewer),
    "lcs": Entry("LC register", "", mistables.r5_lcs, lc_viewer),
    "audit": Entry("Audit trail", "", tables.r9_audit, require_audit_view),
    "mis": Entry("MIS", "", mistables.mis_rows, mis_viewer, True),
    "mis-suppliers": Entry("Supplier performance", "", mistables.r6_suppliers, mis_viewer, True),
    "mis-banks": Entry("Bank-wise LC distribution", "", mistables.r7_banks, mis_viewer, True),
    "mis-compare": Entry("Compare", "", view_exports.compare_table, mis_viewer, True),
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
