"""Module: reports / register reports read from the step tables.
Table builders for the reports that list step records: R1 trade confirmations, R2 contract
reconciliation, R3 vessel checks, R4 financing quotes, R9 audit trail and R10 edited fields. Each
builder takes the checked filters and the user and gives (title, columns, rows). Every report holds
only trades a user confirmed, also with no filter (Q-S6-M01-1).
Scope: BRD S6-A07 (agreed reports; list per Q-S6-A07-2 and the frontend report list)
"""

from collections import Counter

from django.db.models import Count, Q

from apps.core.auditlog import changed_value
from apps.core.models import AuditEntry
from apps.core.names import display_name
from apps.financing.models import BankQuote
from apps.reports.edited import field_counts
from apps.reports.facts import supplier_of, user_confirmed
from apps.reports.mis import all_rows, sees_costs
from apps.reports.tranches import LC_STATUS
from apps.trades.models import ReconciliationLine, Trade, TradeConfirmation
from apps.vessels.checklist import checks_of
from apps.vessels.models import VesselNomination

# Most rows of one register.
ROW_LIMIT = 5000
# Stored LC status by its name on screen.
STORED_STATUS = {name: status for status, name in LC_STATUS.items()}
# Column titles of R1.
R1_COLUMNS = [
    "Trade ID",
    "TC number",
    "Supplier",
    "In supplier master",
    "Received",
    "Read from",
    "Fields not found",
    "Fields edited",
    "Status",
]
# Column titles of R2.
R2_COLUMNS = [
    "Trade ID",
    "TC number",
    "Contract",
    "Field",
    "TC value",
    "Contract value",
    "Outcome",
    "Decision",
    "Reason",
]
# Column titles of R4.
R4_COLUMNS = [
    "Trade ID",
    "TC number",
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


def tc_numbers() -> dict[str, str]:
    """Purpose:  The broker's TC number of every trade, for tables that hold only the Trade ID.
    Inputs:   none.
    Output:   {trade id text: TC number}; a trade without one is left out.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S1-F01-1, Q-S6-F01-1 (both numbers on every report)
    """
    # Trades that have one.
    found = Trade.objects.exclude(tc_reference="").values_list("pk", "tc_reference")
    # By id text.
    return {str(pk): number for pk, number in found}


def trade_scope(filters: dict) -> list[str]:
    """Purpose:  The trades a report may hold: confirmed by a user, and matching the filters.
    Inputs:   filters - checked MIS filters.
    Output:   trade ids as text.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01 (the same filters for every report); default Q-S6-M01-1
    """
    # No filter: every confirmed trade.
    if not filters:
        # Ids only.
        return [str(pk) for pk in user_confirmed().order_by("pk").values_list("pk", flat=True)]
    # Trades of the matching consolidated rows, which hold confirmed trades only.
    return sorted({row["tradeId"] for row in all_rows(filters)})


def scoped(queryset, field: str, filters: dict):
    """Purpose:  Limit a queryset to the confirmed trades the filters allow.
    Inputs:   queryset - records; field - path to the trade id; filters - checked filters.
    Output:   the limited queryset, capped.
    Errors:   none.
    Security: field is a fixed path chosen in code.
    Scope:    BRD S6-A01; default Q-S6-M01-1
    """
    # Allowed trades, capped.
    return queryset.filter(**{f"{field}__in": trade_scope(filters)})[:ROW_LIMIT]


def own_rows(queryset, filters: dict, bank: str, status: str):
    """Purpose:  Apply the bank and LC status filters to the records themselves.
    Inputs:   queryset - LCs or quotes; filters - checked MIS filters; bank, status - paths to the
              record's own bank id and LC status.
    Output:   the limited queryset.
    Errors:   none.
    Security: both paths are fixed in code.
    Scope:    BRD S6-A01; default Q-S6-A01-1
    """
    # Path to the value it must have, for the filters that are set.
    wanted = {bank: filters.get("bank"), status: STORED_STATUS.get(filters.get("status"))}
    # Those only.
    return queryset.filter(**{path: value for path, value in wanted.items() if value is not None})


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


def in_master(trade: Trade) -> str:
    """Purpose:  Say whether the trade's seller is a Supplier Master record.
    Inputs:   trade - the trade.
    Output:   "Yes" or "No".
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M02-1
    """
    # Linked or not.
    return "Yes" if trade.supplier_id else "No"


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
        in_master(c.trade),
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
    # Rows.
    data = [
        [
            line.contract.trade_id,
            line.contract.trade.tc_reference,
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
    return "Contract reconciliation", R2_COLUMNS, data


def r3_vessel_checks(filters: dict, _user) -> tuple:
    """Purpose:  R3: every nomination with its checklist lines.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A04 (checks worked out by the Step 3 module)
    """
    # Nominations linked to a trade.
    nominations = VesselNomination.objects.exclude(trade=None).select_related("trade").order_by("-pk")
    # Table.
    columns = ["Trade ID", "TC number", "Vessel", "IMO", "Nomination status"]
    # And the check line.
    columns += ["Check", "Result", "Value", "Note"]
    # One row per check line.
    data = [
        [n.trade_id, n.trade.tc_reference, n.vessel_name, n.imo_number, n.get_status_display()]
        + [c.name, c.result, c.actual, c.note]
        for n in scoped(nominations, "trade_id", filters)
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
    quotes = BankQuote.objects.select_related("allocation__bank", "allocation__request__trade")
    # The bank and LC status filters hold for the quote's own bank line.
    quotes = own_rows(quotes, filters, "allocation__bank_id", "allocation__lc_application__status")
    # Rows.
    data = [r4_row(q) for q in scoped(quotes.order_by("-pk"), "allocation__request__trade_id", filters)]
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
        q.allocation.request.trade.tc_reference,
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


def audit_scope(filters: dict) -> list[str]:
    """Purpose:  The trade references report R9 may hold.
    Inputs:   filters - checked filters.
    Output:   ids of the confirmed trades that match; with no filter also "", the rows on no trade.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17; default Q-S6-M01-1
    """
    # A filter asks for trades; without one, actions such as a master change are in the report too.
    return trade_scope(filters) + ([] if filters else [""])


def r9_audit(filters: dict, user) -> tuple:
    """Purpose:  R9: every user action with time, user, trade and note (newest first).
    Inputs:   filters - checked filters (trade ids limit it); user - who asks (None for a schedule).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: OWASP A09 - read only; Audit role and administrators only (checked by the catalogue);
              quote values only for financing viewers (Q-S6-A06-1).
    Scope:    BRD S6-F17
    """
    # Rows with actors, newest first, capped.
    rows = AuditEntry.objects.select_related("actor").filter(trade_ref__in=audit_scope(filters))
    # Cost right, and the TC number of each trade.
    costs, numbers = sees_costs(user), tc_numbers()
    # Table.
    columns = ["Time", "User", "Action", "What", "Field", "From", "To", "Record", "Trade ID", "TC number"]
    # Rows with the trade's two numbers.
    data = [
        [*r9_row(r, costs), numbers.get(r.trade_ref, "")]
        for r in rows.order_by("-created_at", "-pk")[:ROW_LIMIT]
    ]
    # Report.
    return "Audit trail", columns, data


def r9_row(r: AuditEntry, costs: bool) -> list:
    """Purpose:  One R9 row.
    Inputs:   r - the audit row with its actor; costs - may see quote values.
    Output:   the cells, in column order, up to the Trade ID.
    Errors:   none.
    Security: Q-S6-A06-1 - quote values read "Hidden" without the right.
    Scope:    BRD S6-F17
    """
    # Field with its old and new value, or nothing.
    changed = changed_value(r, costs)
    # Cells.
    return [
        r.created_at,
        display_name(r.actor, "System"),
        r.action,
        r.note,
        *(changed.get(key) for key in ("field", "from", "to")),
        f"{r.record_type} {r.record_id}",
        r.trade_ref,
    ]


def r10_edited(filters: dict, _user) -> tuple:
    """Purpose:  R10: share of extracted fields users edited, by document type and supplier.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: counts only; no quote value is shown.
    Scope:    BRD S6-W05 (share of fields edited); default Q-S6-W05-1
    """
    # Trades in scope.
    ids = trade_scope(filters)
    # Their suppliers.
    trades = Trade.objects.filter(pk__in=ids).select_related("supplier")
    # Supplier of each, and whether it is in the master.
    owners = {t.pk: (supplier_of(t), in_master(t)) for t in trades}
    # Field counts per group, and edited counts.
    total, edited = Counter(), Counter()
    # Each document once.
    for label, trade_id, read, changed in field_counts(ids):
        # Its group.
        key = (label, *owners[trade_id])
        # Counted.
        total[key], edited[key] = total[key] + read, edited[key] + changed
    # Table.
    columns = [
        "Document",
        "Supplier",
        "In supplier master",
        "Fields read",
        "Fields edited",
        "Share edited (%)",
    ]
    # One row per group.
    data = [
        [*key, count, edited[key], round(100 * edited[key] / count, 1)]
        for key, count in sorted(total.items())
    ]
    # Report.
    return "Edited fields", columns, data
