"""Module: trades / trade, confirmation and contract API.
Trade pipeline list and detail, and the Step 1 and Step 2 actions: confirm or reject the
confirmation, accept variances, approve or reject the contract, upload a contract by hand.
Scope: SOW steps 1-2
"""

from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404, read_upload
from apps.core.audit import history_for
from apps.core.errors import AccessDenied, NotFound
from apps.core.models import AuditEntry
from apps.core.roles import Area, require_change, roles_of
from apps.extraction.jobs import extraction_service
from apps.extraction.service import ingest_upload
from apps.mailbox.models import DocumentKind
from apps.trades import confirmation as tc_service
from apps.trades import contract as sc_service
from apps.trades.models import ReconciliationLine, Trade

# Filters the trade list accepts: query parameter -> lookup.
TRADE_FILTERS = {"stage": "stage", "supplier": "supplier_id"}
# Confirmation actions: name -> service function.
CONFIRMATION_ACTIONS = {"confirm": tc_service.confirm, "reject": tc_service.reject}
# Contract actions: name -> service function.
CONTRACT_ACTIONS = {"approve": sc_service.approve, "reject": sc_service.reject}


class TradeSerializer(serializers.ModelSerializer):
    """One trade row for the pipeline list."""

    # Supplier name for display.
    supplier_name = serializers.CharField(source="supplier.name", default="", read_only=True)

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = Trade
        # Every column; there is nothing secret on a trade.
        fields = "__all__"


class LineSerializer(serializers.ModelSerializer):
    """One reconciliation line."""

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = ReconciliationLine
        # Columns.
        fields = ["id", "key", "label", "tc_value", "sc_value", "outcome", "note", "is_accepted"]


class AuditSerializer(serializers.ModelSerializer):
    """One audit row."""

    # Who acted; "system" for automatic actions.
    actor_name = serializers.SerializerMethodField()

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = AuditEntry
        # Columns.
        fields = ["created_at", "actor_name", "action", "note"]

    def get_actor_name(self, entry: AuditEntry) -> str:
        """Purpose:  Name the actor of an audit row.
        Inputs:   entry - the audit row.
        Output:   the user name, or "system".
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-6
        """
        # System actions have no actor.
        return entry.actor.get_username() if entry.actor else "system"


def require_any_role(user) -> None:
    """Purpose:  Stop users who hold no application role.
    Inputs:   user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - every role views the trade pipeline; no role sees nothing.
    Scope:    SOW steps 1-6
    """
    # At least one role.
    if not roles_of(user):
        # Refuse.
        raise AccessDenied(code="TRADES_VIEW_DENIED", message="You do not have access to view this.")


def trade_detail_data(trade: Trade) -> dict:
    """Purpose:  Build the trade detail: trade, confirmation, contract, comparison and history.
    Inputs:   trade - the trade.
    Output:   dict for the response.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Optional related rows.
    confirmation, contract = getattr(trade, "confirmation", None), getattr(trade, "contract", None)
    # History of the trade, its confirmation and its contract.
    history = history_for([trade, confirmation, contract])
    # Combined answer.
    return {
        "trade": TradeSerializer(trade).data,
        "confirmation": confirmation
        and {"status": confirmation.status, "extraction": confirmation.extraction_id},
        "contract": contract
        and {"status": contract.status, "source": contract.source, "extraction": contract.extraction_id},
        "reconciliation": LineSerializer(contract.reconciliation.all(), many=True).data if contract else [],
        "history": AuditSerializer(history[:100], many=True).data,
    }


@api_view(["GET"])
def trade_list(request: Request) -> Response:
    """Purpose:  List trades, newest first, with stage, supplier and reference search filters.
    Inputs:   request - query parameters stage, supplier, q, page.
    Output:   one page of trades.
    Errors:   AccessDenied for users with no role.
    Security: OWASP A01; filters map to fixed fields only.
    Scope:    SOW steps 1-6
    """
    # Any role.
    require_any_role(request.user)
    # Known filters only.
    wanted = {
        field: request.query_params[name]
        for name, field in TRADE_FILTERS.items()
        if name in request.query_params
    }
    # Base list with supplier names in the same query.
    trades = Trade.objects.filter(**wanted).select_related("supplier")
    # Reference search on either number.
    search = request.query_params.get("q", "").strip()
    # Apply the search when given.
    trades = (
        trades.filter(tc_reference__icontains=search) | trades.filter(contract_reference__icontains=search)
        if search
        else trades
    )
    # One page.
    paginator = PageNumberPagination()
    # Paged answer.
    return paginator.get_paginated_response(
        TradeSerializer(paginator.paginate_queryset(trades, request), many=True).data
    )


@api_view(["GET"])
def trade_detail(request: Request, pk: int) -> Response:
    """Purpose:  Show one trade with its confirmation, contract, comparison and history.
    Inputs:   request - signed-in request; pk - trade id.
    Output:   the trade detail.
    Errors:   AccessDenied, NotFound.
    Security: OWASP A01.
    Scope:    SOW steps 1-2
    """
    # Any role.
    require_any_role(request.user)
    # The trade.
    trade = get_or_404(Trade.objects.select_related("supplier"), pk)
    # Detail answer.
    return Response(trade_detail_data(trade))


def run_action(actions: dict, name: str, record, request: Request) -> None:
    """Purpose:  Run one named step action on a record.
    Inputs:   actions - name -> service function; name - action asked; record - the step record;
              request - the request (user and optional reason).
    Output:   none.
    Errors:   NotFound for unknown actions or a missing record; the service's own errors.
    Security: the service enforces role and state through the workflow.
    Scope:    SOW steps 1-2
    """
    # Unknown actions and missing records look the same.
    if name not in actions or record is None:
        # Refuse.
        raise NotFound(code="ACTION_NOT_FOUND", message="This action is not available.")
    # Reject takes a reason; the others do not.
    extra = [str(request.data.get("reason", ""))] if name == "reject" else []
    # Run it.
    actions[name](record, request.user, *extra)


@api_view(["POST"])
def confirmation_action(request: Request, pk: int, action: str) -> Response:
    """Purpose:  Confirm or reject a trade's confirmation.
    Inputs:   request - optional {"reason"}; pk - trade id; action - "confirm" or "reject".
    Output:   the trade detail after the action.
    Errors:   NotFound, AccessDenied, InvalidTransition.
    Security: enforced in the service.
    Scope:    SOW step 1
    """
    # The trade.
    trade = get_or_404(Trade.objects.all(), pk)
    # Run the action.
    run_action(CONFIRMATION_ACTIONS, action, getattr(trade, "confirmation", None), request)
    # Fresh detail.
    return Response(trade_detail_data(Trade.objects.get(pk=pk)))


@api_view(["POST"])
def contract_action(request: Request, pk: int, action: str) -> Response:
    """Purpose:  Approve or reject a trade's contract.
    Inputs:   request - optional {"reason"}; pk - trade id; action - "approve" or "reject".
    Output:   the trade detail after the action.
    Errors:   NotFound, AccessDenied, InvalidTransition, ValidationFailed.
    Security: enforced in the service.
    Scope:    SOW step 2
    """
    # The trade.
    trade = get_or_404(Trade.objects.all(), pk)
    # Run the action.
    run_action(CONTRACT_ACTIONS, action, getattr(trade, "contract", None), request)
    # Fresh detail.
    return Response(trade_detail_data(Trade.objects.get(pk=pk)))


@api_view(["POST"])
def accept_line(request: Request, pk: int) -> Response:
    """Purpose:  Accept one variance between confirmation and contract.
    Inputs:   request - signed-in request; pk - reconciliation line id.
    Output:   the saved line.
    Errors:   NotFound, AccessDenied.
    Security: enforced in the service.
    Scope:    SOW step 2
    """
    # The line.
    line = get_or_404(ReconciliationLine.objects.select_related("contract"), pk)
    # Accept it.
    return Response(LineSerializer(sc_service.accept_variance(line, request.user)).data)


@api_view(["POST"])
def contract_upload(request: Request) -> Response:
    """Purpose:  Upload a contract by hand, linked to a chosen trade or as a new trade.
    Inputs:   request - multipart "file", optional "trade" id.
    Output:   the trade detail of the contract's trade.
    Errors:   AccessDenied, NotFound, ValidationFailed, UpstreamFailed.
    Security: OWASP A01 change check before anything is stored; A04 upload checks in read_upload.
    Scope:    SOW step 2 (manual upload, no Trade Confirmation)
    """
    # Trade team only.
    require_change(request.user, Area.SALES_CONTRACT)
    # Checked file.
    upload = read_upload(request)
    # Chosen trade, if any; only trades waiting for a contract can be chosen.
    trade = (
        get_or_404(sc_service.waiting_trades(), request.data["trade"]) if request.data.get("trade") else None
    )
    # Stored file and its fields.
    extraction = ingest_upload(extraction_service(), upload, DocumentKind.SALES_CONTRACT, request.user)
    # Contract record.
    contract = sc_service.on_sales_contract(extraction, trade)
    # Detail of its trade.
    return Response(trade_detail_data(contract.trade), status=201)
