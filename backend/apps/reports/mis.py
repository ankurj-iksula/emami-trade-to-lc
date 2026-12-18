"""Module: reports / consolidated MIS view.
Builds MisData: the consolidated rows (one per bank tranche), supplier and bank statistics and the
lifecycle measures, with the filters applied. Funding codes and confirmation costs are shown only to
users with the financing view right (Q-S6-A06-1).
Scope: BRD S6-A01 to S6-A05, S6-W05, S6-F01 to S6-F17; contract mis(filters) -> GET /api/mis
"""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.roles import Area, can_view, require_view
from apps.reports.choices import supplier_choices, vessel_choices
from apps.reports.facts import confirmed_trades, trade_parts
from apps.reports.misfilters import clean_filters, row_matches
from apps.reports.stats import bank_stats, measures, supplier_stats
from apps.reports.tranches import tranches_of

# Columns hidden from users without the financing view right.
FINANCE_KEYS = ("fundingCode", "confPct")
# Date stamps of an LC and the tranche key each comes from.
LC_STAMPS = {
    "lcSubmitted": "_lcSubmitted",
    "lcPackApproved": "_lcApproved",
    "lcSent": "_lcSent",
    "lcIssued": "_lcIssued",
}


def joined(part: dict, tranche: dict, allocation_at) -> dict:
    """Purpose:  One consolidated row: the trade part, one tranche part and every date stamp.
    Inputs:   part - trade part; tranche - tranche part; allocation_at - allocation approval time.
    Output:   the row, still with its "_" keys.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A02-1 (trade values repeat on each tranche row)
    """
    # LC stamps of this tranche; each bank's LC has its own.
    stamps = {name: tranche.pop(key, None) for name, key in LC_STAMPS.items()}
    # Row.
    return part | tranche | {"dates": part["dates"] | {"allocationApproved": allocation_at} | stamps}


def every_row() -> list[dict]:
    """Purpose:  Every consolidated row, before any filter.
    Inputs:   none.
    Output:   rows with their "_" keys (for statistics).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A02
    """
    # Rows of every confirmed trade.
    rows = []
    # Trade by trade.
    for trade, part in trade_parts(confirmed_trades()):
        # Tranches and allocation time.
        tranches, allocation_at = tranches_of(trade)
        # One row per tranche.
        rows += [joined(part, tranche, allocation_at) for tranche in tranches]
    # Every row.
    return rows


def all_rows(filters: dict) -> list[dict]:
    """Purpose:  Every consolidated row that matches the filters.
    Inputs:   filters - checked filters.
    Output:   rows with their "_" keys (for statistics).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A02
    """
    # Filtered.
    return [row for row in every_row() if row_matches(row, filters)]


def public_row(row: dict, finance: bool) -> dict:
    """Purpose:  A row in the MisRow shape, without internal keys and hidden costs.
    Inputs:   row - consolidated row; finance - may see funding codes and costs.
    Output:   the MisRow dict.
    Errors:   none.
    Security: Q-S6-A06-1.
    Scope:    BRD S6-A02, S6-A06
    """
    # Internal keys out.
    shown = {key: value for key, value in row.items() if not key.startswith("_")}
    # Costs hidden when not allowed.
    return shown if finance else shown | dict.fromkeys(FINANCE_KEYS)


def sees_costs(user) -> bool:
    """Purpose:  Say whether funding codes and confirmation costs may be shown.
    Inputs:   user - who asks; None for a scheduled run (its file is then served to financing viewers only).
    Output:   True for a scheduled run or a user with the financing view right.
    Errors:   none.
    Security: Q-S6-A06-1.
    Scope:    BRD S6-A06
    """
    # Schedules keep costs; their files are marked restricted.
    return user is None or can_view(user, Area.FINANCING)


def mis_data(filters: dict, user) -> dict:
    """Purpose:  The whole MIS view for one user.
    Inputs:   filters - checked filters; user - who asks.
    Output:   the MisData dict {rows, suppliers, banks, measures, choices}.
    Errors:   none.
    Security: Q-S6-A06-1 - costs only for financing viewers.
    Scope:    BRD S6-A01 to S6-A05, S6-W05
    """
    # Financing view right.
    finance = sees_costs(user)
    # Every row gives the filter choices; the filtered ones give the rest.
    every = every_row()
    # Rows shown.
    rows = [row for row in every if row_matches(row, filters)]
    # View shape.
    return {
        "rows": [public_row(row, finance) for row in rows],
        "suppliers": supplier_stats(rows, finance),
        "banks": bank_stats(rows, finance),
        "measures": measures(rows),
        "choices": {"suppliers": supplier_choices(every), "vessels": vessel_choices(every)},
    }


@api_view(["GET"])
def mis_view(request: Request) -> Response:
    """Purpose:  The consolidated MIS view with the filters in the query string.
    Inputs:   request - GET with MisFilters as query parameters.
    Output:   the MisData dict.
    Errors:   AccessDenied without the MIS view right; ValidationFailed for bad filters.
    Security: OWASP A01 MIS view right; A03 checked filters.
    Scope:    contract mis(filters) -> GET /api/mis
    """
    # MIS view right.
    require_view(request.user, Area.MIS)
    # View.
    return Response(mis_data(clean_filters(request.query_params.dict()), request.user))
