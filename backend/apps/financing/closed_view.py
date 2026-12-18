"""Module: financing / earlier closed requests on the trade screen.
Builds the "closedFinancing" key of TradeDetail: every closed Financing Request of the trade in the
Financing shape (status "closed", closedReason, closedAt), newest first, leaving out the one the
financing section already shows. Two queries whatever the number of requests.
Scope: SOW step 4, BRD S4-M04; default Q-S4-M04-1
"""

from django.db.models import F

from apps.core.roles import Area, can_view
from apps.financing.closed import CLOSED
from apps.financing.models import BankAllocation, FinancingRequest
from apps.financing.quote_views import without_costs
from apps.financing.records import live_request
from apps.financing.sections import LINE_JOINS, financing_view
from apps.trades.models import Trade


def closed_requests(trade: Trade) -> list[FinancingRequest]:
    """Purpose:  The trade's closed requests, newest first.
    Inputs:   trade - the trade.
    Output:   the requests with their vessel and users joined.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # One query, newest closed first.
    return list(
        FinancingRequest.objects.filter(trade=trade, status=CLOSED)
        .select_related("nomination", "submitted_by", "approved_by")
        .order_by(F("closed_at").desc(nulls_last=True), "-created_at", "-pk")
    )


def lines_by_request(requests: list[FinancingRequest]) -> dict[int, list[BankAllocation]]:
    """Purpose:  The active bank lines of many requests in one query.
    Inputs:   requests - the requests.
    Output:   request id to its lines, in the order Treasury added them.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # Every active line of the requests.
    rows = BankAllocation.objects.filter(request__in=requests, active=True).select_related(*LINE_JOINS)
    # Empty list per request so a request without banks still shows.
    found: dict[int, list[BankAllocation]] = {request.pk: [] for request in requests}
    # Group in order.
    for line in rows.order_by("created_at", "pk"):
        # One line.
        found[line.request_id].append(line)
    # Grouped.
    return found


def closed_section(trade: Trade, user) -> dict:
    """Purpose:  Key "closedFinancing" of the trade screen.
    Inputs:   trade - the trade; user - who asks.
    Output:   {"closedFinancing": list of Financing dicts with status "closed"}; empty when none.
    Errors:   none.
    Security: OWASP A01 - costs are null for users without the financing view right
              (default Q-S6-A06-1).
    Scope:    default Q-S4-M04-1
    """
    # Closed requests, newest first.
    requests = closed_requests(trade)
    # The one the financing section shows is not repeated.
    shown = not_shown(trade, requests)
    # Bank lines of all of them at once.
    lines = lines_by_request(shown)
    # Screen shape of each.
    views = [financing_view(trade, request, lines[request.pk]) for request in shown]
    # Costs only for financing viewers.
    return {"closedFinancing": views if can_view(user, Area.FINANCING) else list(map(without_costs, views))}


def not_shown(trade: Trade, requests: list[FinancingRequest]) -> list[FinancingRequest]:
    """Purpose:  The closed requests the financing section does not already show.
    Inputs:   trade - the trade; requests - its closed requests, newest first.
    Output:   all of them, or all but the newest when the trade has no live request (the financing
              section then shows the newest closed one).
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # A live request is shown, so every closed one is listed.
    if not requests or live_request(trade) is not None:
        # All of them.
        return requests
    # The newest is already shown.
    return requests[1:]
