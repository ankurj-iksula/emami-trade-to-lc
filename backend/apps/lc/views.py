"""Module: lc / LC register endpoint.
GET /api/lcs: every LC, in the frontend Lc shape, with one of the five Q13 statuses. A draft on hold and
a cancelled draft are listed to read, as "Draft" with a flag. Funding code and confirmation cost are
shown only to users who may view the financing area.
Scope: BRD S5-A09, S5-W12, S6-D04; defaults Q13, Q-S5-W12-1, Q-S6-A06-1
"""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.roles import Area, can_view, require_view
from apps.lc.models import LCApplication
from apps.lc.packs import flags_of, shown_state
from apps.lc.sections import number

# Most rows answered at once.
MAX_ROWS = 1000


def lc_row(app: LCApplication, show_financing: bool) -> dict:
    """Purpose:  One LC in the frontend Lc shape.
    Inputs:   app - the LC application with its trade; show_financing - financing view right.
    Output:   the Lc dict.
    Errors:   none.
    Security: OWASP A01 - funding values only for financing viewers.
    Scope:    BRD S6-D04; default Q-S6-A06-1
    """
    # Trade of the LC.
    trade = app.trade
    # Screen shape; unknown values stay null.
    return (
        financing_part(app, show_financing)
        | flags_of(app)
        | {
            "id": str(app.pk),
            "no": app.lc_number or None,
            "issued": app.issued_on.isoformat() if app.issued_on else None,
            "bank": str(app.bank_id),
            "supplier": str(trade.supplier_id or trade.seller_name),
            "commodity": trade.commodity,
            "qty": float(app.quantity_mt),
            "amount": float(app.amount),
            "tenorDays": app.tenor_days,
            "status": shown_state(app).label,
            "trade": str(trade.pk),
            "tc": trade.tc_reference,
            "vessel": app.vessel_name or None,
        }
    )


def financing_part(app: LCApplication, show_financing: bool) -> dict:
    """Purpose:  Funding code and confirmation cost of an LC, for financing viewers only.
    Inputs:   app - the LC application; show_financing - financing view right.
    Output:   {"fundingCode", "confPct"}; both null when the user may not see them or they are unknown.
    Errors:   none.
    Security: OWASP A01 - hidden from users without the financing view right.
    Scope:    default Q-S6-A06-1
    """
    # Hidden values.
    if not show_financing:
        # Both null.
        return {"fundingCode": None, "confPct": None}
    # Known values only.
    return {"fundingCode": app.funding_code or None, "confPct": number(app.confirmation_pct)}


@api_view(["GET"])
def lc_list(request: Request) -> Response:
    """Purpose:  The LC register.
    Inputs:   request - GET.
    Output:   list of Lc dicts, newest first.
    Errors:   AccessDenied for users who may not view the LC area.
    Security: OWASP A01 - require_view on the LC area.
    Scope:    BRD S6-D04
    """
    # Role check.
    require_view(request.user, Area.LC)
    # Financing values are shown only to financing viewers.
    show = can_view(request.user, Area.FINANCING)
    # Every LC, earlier drafts included (Q-S5-W12-1).
    rows = LCApplication.objects.select_related("trade").order_by("-created_at", "-pk")[:MAX_ROWS]
    # Screen shape.
    return Response([lc_row(app, show) for app in rows])
