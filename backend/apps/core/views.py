"""Module: core / health and profile endpoints.
Health check for Azure Container Apps, and the signed-in user's roles for the screens.
Scope: infra
"""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.roles import Area, can_change, can_view, roles_of


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    """Purpose:  Tell the hosting platform that the web app is up.
    Inputs:   request - the HTTP request.
    Output:   {"status": "ok"}.
    Errors:   none.
    Security: open on purpose; returns no data.
    Scope:    infra
    """
    # A fixed answer; no database call so it stays cheap.
    return Response({"status": "ok"})


@api_view(["GET"])
def me(request: Request) -> Response:
    """Purpose:  Tell the screens who is signed in and what each area allows.
    Inputs:   request - the HTTP request of a signed-in user.
    Output:   user name, roles, and view/change flags per area.
    Errors:   none; anonymous users are refused by the default permission.
    Security: OWASP A01 - flags come from roles.py, the single rule source.
              Screens only hide buttons; the API enforces.
    Scope:    SOW steps 1-6
    """
    # The user of this request.
    user = request.user
    # One entry per area with both flags.
    areas = {area.value: {"view": can_view(user, area), "change": can_change(user, area)} for area in Area}
    # Send names and flags only.
    return Response(
        {"username": user.get_username(), "roles": sorted(r.value for r in roles_of(user)), "areas": areas}
    )
