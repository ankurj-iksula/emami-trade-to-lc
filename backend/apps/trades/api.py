"""Module: trades / trade API.
The three trade calls of frontend/API_CONTRACT.md: list, one trade, and one command. Every command
goes through the command engine; this file holds no business rule (ADR-001).
Scope: SOW steps 1-5 (user actions), step 6 automation line 2 (consolidated view)
"""

from django.db import transaction
from django.db.models import Prefetch
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404
from apps.core.engines.commands import dispatch
from apps.core.errors import AccessDenied, ValidationFailed
from apps.core.roles import roles_of
from apps.extraction.routing import trade_changed
from apps.mailbox.models import InboundEmail
from apps.trades.detail import trade_card, trade_detail
from apps.trades.models import Trade

# Joins every list row needs, so the list is a fixed number of queries.
LIST_JOINS = ("supplier", "owner")
# Emails of all listed trades in one query, without their long texts.
EMAILS = Prefetch("inbound_emails", InboundEmail.objects.only("trade_id", "sender", "received_at"))


def require_any_role(user) -> None:
    """Purpose:  Stop users who hold no application role.
    Inputs:   user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - every role views the trade pipeline; a user with no role sees nothing.
    Scope:    SOW steps 1-6
    """
    # At least one role.
    if not roles_of(user):
        # Refuse.
        raise AccessDenied(code="TRADES_VIEW_DENIED", message="You do not have access to view this.")


def trades_for(user):
    """Purpose:  The trades a user may see.
    Inputs:   user - the request user.
    Output:   a queryset of trades with list joins.
    Errors:   AccessDenied for a user with no role.
    Security: OWASP A01 - one place decides visibility.
    Scope:    SOW steps 1-6
    """
    # Role first.
    require_any_role(user)
    # Every role sees every trade (the scope gives no per-trade restriction).
    return Trade.objects.select_related(*LIST_JOINS)


@api_view(["GET"])
def trade_list(request: Request) -> Response:
    """Purpose:  List trades, newest first, in the frontend list shape.
    Inputs:   request - GET.
    Output:   list of Trade dicts.
    Errors:   AccessDenied.
    Security: OWASP A01.
    Scope:    SOW step 6 automation line 2
    """
    # Visible trades, newest first, capped.
    trades = (
        trades_for(request.user)
        .select_related("confirmation__extraction__reviewed_by", "contract", "supplier")
        .prefetch_related(EMAILS, "nominations")
        .order_by("-created_at", "-pk")[:500]
    )
    # Screen shape.
    return Response([trade_card(trade, request.user) for trade in trades])


@api_view(["GET"])
def trade_view(request: Request, pk: int) -> Response:
    """Purpose:  Everything one trade screen needs.
    Inputs:   request - GET; pk - trade id.
    Output:   the TradeDetail dict.
    Errors:   AccessDenied, NotFound.
    Security: OWASP A01 - same answer for missing and hidden trades.
    Scope:    every step's screen
    """
    # Visible trade or 404.
    trade = get_or_404(trades_for(request.user), pk)
    # Screen shape.
    return Response(trade_detail(trade, request.user))


@api_view(["POST"])
def trade_action(request: Request, pk: int) -> Response:
    """Purpose:  Run one command on a trade and answer with the updated trade.
    Inputs:   request - POST with a TradeAction body; pk - trade id.
    Output:   the TradeDetail dict.
    Errors:   ValidationFailed, AccessDenied, NotFound, InvalidTransition.
    Security: OWASP A01 role and state checks in the command engine; A08 body must be an object;
              the trade row is locked so two users cannot change it at once.
    Scope:    SOW steps 1-5 user actions
    """
    # Only a JSON object is a command.
    if not isinstance(request.data, dict):
        # Plain message.
        raise ValidationFailed(code="COMMAND_SHAPE", message="Send one action as a JSON object.")
    # Lock, change and audit in one transaction.
    with transaction.atomic():
        # Visible trade, locked.
        trade = get_or_404(trades_for(request.user).select_for_update(of=("self",)), pk)
        # Engine does checks, change and audit.
        dispatch(trade, request.data, request.user)
        # Later steps follow, with the trade as it is now.
        trade_changed(Trade.objects.get(pk=pk), request.user)
    # Fresh view of the saved trade.
    return Response(trade_detail(Trade.objects.select_related(*LIST_JOINS).get(pk=pk), request.user))
