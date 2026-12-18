"""Module: reports / register reports read from the step tables.
Table builders for the reports that list step records: R1 trade confirmations, R2 contract
reconciliation, R3 vessel checks, R4 financing quotes, R9 audit trail and R10 edited fields. Each
builder takes the checked filters and the user and gives (title, columns, rows).
Scope: BRD S6-A07 (agreed reports; list per Q-S6-A07-2 and the frontend report list R1 to R10)
"""

from collections import Counter

from django.db.models import Count, Q

from apps.core.models import AuditEntry
from apps.core.names import display_name
from apps.extraction.models import ExtractedField
from apps.financing.models import BankQuote
from apps.reports.facts import supplier_of
from apps.reports.mis import all_rows
from apps.trades.models import ReconciliationLine, SalesContract, TradeConfirmation
from apps.vessels.checklist import checks_of
from apps.vessels.models import VesselNomination

# Most rows of one register.
ROW_LIMIT = 5000
# Column titles of R1.
R1_COLUMNS = [
    "Trade ID",
    "TC number",
    "Supplier",
    "Received",
    "Read from",
    "Fields not found",
    "Fields edited",
    "Status",
]
# Column titles of R4.
R4_COLUMNS = [
    "Trade ID",
    "Bank",
    "Allocated MT",
    "Funding code",
    "Confirmation cost (% per year)",
    "Tenor (days)",
    "Margin (%)",
    "Reference rate",
    "Valid until",
    "Remarks",
    "Status",
]


def trade_scope(filters: dict) -> list[str] | None:
    """Purpose:  The trade ids the filters allow, or None when no filter is set.
    Inputs:   filters - checked MIS filters.
    Output:   trade ids, or None for every trade.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01 (the same filters for every report)
    """
    # No filter: every trade.
    if not filters:
        # All.
        return None
    # One trade: that trade, confirmed or not.
    if set(filters) == {"trade"}:
        # Just it.
        return [filters["trade"]]
    # Trades of the matching consolidated rows.
    return sorted({row["tradeId"] for row in all_rows(filters)})


def scoped(queryset, field: str, filters: dict):
    """Purpose:  Limit a queryset to the trades the filters allow.
    Inputs:   queryset - records; field - path to the trade id; filters - checked filters.
    Output:   the limited queryset, capped.
    Errors:   none.
    Security: field is a fixed path chosen in code.
    Scope:    BRD S6-A01
    """
    # Allowed trades.
    ids = trade_scope(filters)
    # Limited when filters are set.
    queryset = queryset if ids is None else queryset.filter(**{f"{field}__in": ids})
    # Capped.
    return queryset[:ROW_LIMIT]


def r1_confirmations(filters: dict, _user) -> tuple:
    """Purpose:  R1: every trade confirmation, with how it was read and the fields not found and edited.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none.
    Scope:    BRD S1-W05, S6-W05 (share of fields edited)
    """
    # Confirmations with counts of empty and edited fields.
    rows = TradeConfirmation.objects.select_related("trade__supplier", "extraction").annotate(
        missing=Count("extraction__fields", filter=Q(extraction__fields__extracted_value="")),
        edited=Count("extraction__fields", filter=~Q(extraction__fields__edited_value="")),
    )
    # Rows.
    data = [r1_row(c) for c in scoped(rows.order_by("-pk"), "trade_id", filters)]
    # Report.
    return "Trade confirmations", R1_COLUMNS, data


def r1_row(c: TradeConfirmation) -> list:
    """Purpose:  One R1 row.
    Inputs:   c - the confirmation with its counts.
    Output:   the cells, in R1_COLUMNS order.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-W05
    """
    # Cells.
    return [
        c.trade_id,
        c.trade.tc_reference,
        supplier_of(c.trade),
        c.created_at,
        getattr(c.extraction, "reader", ""),
        c.missing,
        c.edited,
        c.get_status_display(),
    ]


def r2_reconciliation(filters: dict, _user) -> tuple:
    """Purpose:  R2: every difference between TC and contract, with the decision and its reason.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A03, S6-W05 (variances per trade)
    """
    # Lines with their contracts.
    lines = ReconciliationLine.objects.select_related("contract__trade").order_by("contract__trade_id", "pk")
    # Table.
    columns = ["Trade ID", "Contract", "Field", "TC value", "Contract value", "Outcome", "Decision", "Reason"]
    # Rows.
    data = [
        [
            line.contract.trade_id,
            line.contract.trade.contract_reference,
            line.label,
            line.tc_value,
            line.sc_value,
            line.get_outcome_display(),
            line.decision,
            line.decision_note,
        ]
        for line in scoped(lines, "contract__trade_id", filters)
    ]
    # Report.
    return "Contract reconciliation", columns, data


def r3_vessel_checks(filters: dict, _user) -> tuple:
    """Purpose:  R3: every nomination with its checklist lines.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04 (checks worked out by the Step 3 module)
    """
    # Nominations linked to a trade.
    nominations = scoped(VesselNomination.objects.exclude(trade=None).order_by("-pk"), "trade_id", filters)
    # Table.
    columns = ["Trade ID", "Vessel", "IMO", "Nomination status", "Check", "Result", "Value", "Note"]
    # One row per check line.
    data = [
        [n.trade_id, n.vessel_name, n.imo_number, n.get_status_display(), c.name, c.result, c.actual, c.note]
        for n in nominations
        for c in checks_of(n)
    ]
    # Report.
    return "Vessel checks", columns, data


def r4_quotes(filters: dict, _user) -> tuple:
    """Purpose:  R4: every bank quote with funding code, confirmation cost, tenor and margin.
    Inputs:   filters - checked filters; _user - unused (the caller checks the financing view right).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: Q-S6-A06-1 - only for financing viewers (checked by the catalogue).
    Scope:    BRD S4-A04, S4-A05
    """
    # Quotes with their bank lines.
    quotes = BankQuote.objects.select_related("allocation__bank", "allocation__request").order_by("-pk")
    # Rows.
    data = [r4_row(q) for q in scoped(quotes, "allocation__request__trade_id", filters)]
    # Report.
    return "Financing quotes", R4_COLUMNS, data


def r4_row(q: BankQuote) -> list:
    """Purpose:  One R4 row.
    Inputs:   q - the quote with its bank line.
    Output:   the cells, in R4_COLUMNS order.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A04
    """
    # Cells.
    return [
        q.allocation.request.trade_id,
        str(q.allocation.bank),
        q.allocation.allocated_mt,
        q.funding_code,
        q.confirmation_cost_pct,
        q.tenor_days,
        q.margin_pct,
        q.reference_rate,
        q.valid_until,
        q.remarks,
        q.get_status_display(),
    ]


def r9_audit(filters: dict, _user) -> tuple:
    """Purpose:  R9: every user action with time, user, trade and note (newest first).
    Inputs:   filters - checked filters (trade ids limit it); _user - unused (the catalogue checks the right).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: OWASP A09 - read only; Audit role and administrators only (checked by the catalogue).
    Scope:    BRD S6-F17
    """
    # Rows with actors, newest first.
    rows = scoped(
        AuditEntry.objects.select_related("actor").order_by("-created_at", "-pk"), "trade_ref", filters
    )
    # Table.
    columns = ["Time", "User", "Action", "What", "Field", "From", "To", "Record", "Trade ID"]
    # Rows.
    data = [
        [
            r.created_at,
            display_name(r.actor, "System"),
            r.action,
            r.note,
            r.field,
            r.old_value,
            r.new_value,
            f"{r.record_type} {r.record_id}",
            r.trade_ref,
        ]
        for r in rows
    ]
    # Report.
    return "Audit trail", columns, data


def r10_edited(filters: dict, _user) -> tuple:
    """Purpose:  R10: share of extracted fields users edited, by document type and supplier.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05 (share of fields edited)
    """
    # Reading id to (document, supplier) for TCs and contracts in scope.
    owners = {
        record.extraction_id: (label, supplier_of(record.trade))
        for model, label in ((TradeConfirmation, "Trade confirmation"), (SalesContract, "Sales contract"))
        for record in scoped(model.objects.select_related("trade__supplier"), "trade_id", filters)
    }
    # Field counts per group, and edited counts.
    total, edited = Counter(), Counter()
    # Each field once.
    for reading, value in ExtractedField.objects.filter(extraction_id__in=owners).values_list(
        "extraction_id", "edited_value"
    ):
        # Count it, and its edit.
        total[owners[reading]], edited[owners[reading]] = (
            total[owners[reading]] + 1,
            edited[owners[reading]] + bool(value),
        )
    # Table.
    columns = ["Document", "Supplier", "Fields read", "Fields edited", "Share edited (%)"]
    # One row per group.
    data = [
        [*key, count, edited[key], round(100 * edited[key] / count, 1)]
        for key, count in sorted(total.items())
    ]
    # Report.
    return "Edited fields", columns, data
