"""Module: masters / master data API.
Reads every master list and saves one master row. Templates of banks, rules, email templates and
admin lists have their own modules.
Scope: contract masters() and saveMaster(); SOW steps 1-5 (master data)
"""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.views import require_admin
from apps.masters.shapes import VIEWS, all_masters
from apps.masters.writers import save_master
from apps.trades.api import require_any_role


@api_view(["GET"])
def masters(request: Request) -> Response:
    """Purpose:  Every master list.
    Inputs:   request - GET.
    Output:   the Masters dict.
    Errors:   AccessDenied for users with no role.
    Security: OWASP A01 - every role reads master names (trade, LC and MIS screens show them).
    Scope:    contract masters() -> GET /api/masters
    """
    # Any role.
    require_any_role(request.user)
    # Screen shape.
    return Response(all_masters())


@api_view(["PUT"])
def master_save(request: Request, kind: str, key: str) -> Response:
    """Purpose:  Create or change one master row.
    Inputs:   request - PUT with the screen row; kind - master kind; key - id (IMO number for vessels).
    Output:   the saved row in its screen shape.
    Errors:   AccessDenied, NotFound, ValidationFailed.
    Security: OWASP A01 admin only; checks and audit in writers.save_master.
    Scope:    contract saveMaster -> PUT /api/masters/{kind}/{id}
    """
    # Admin only.
    require_admin(request.user)
    # Saved row, in its screen shape.
    return Response(VIEWS[kind](save_master(kind, key, request.data, request.user)))
