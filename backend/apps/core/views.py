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


def initials_of(name: str) -> str:
    """Purpose:  Two-letter initials for the avatar.
    Inputs:   name - full name or user name.
    Output:   up to two capital letters.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # First letter of the first two words.
    return "".join(word[0] for word in name.split()[:2]).upper() or "?"


@api_view(["GET"])
def me(request: Request) -> Response:
    """Purpose:  Tell the screens who is signed in, their role and what each area allows.
    Inputs:   request - the HTTP request of a signed-in user.
    Output:   the Me shape {name, role, title, initials, isAdmin} plus view/change flags per area.
    Errors:   none; anonymous users get 401 from the default permission.
    Security: OWASP A01 - flags come from roles.py, the single rule source. Screens only hide
              buttons; the API enforces every rule again.
    Scope:    SOW steps 1-6
    """
    # The signed-in user.
    user = request.user
    # Display name.
    name = user.get_full_name() or user.get_username()
    # Role names, sorted for a stable answer.
    roles = sorted(role.value for role in roles_of(user))
    # Screen shape.
    return Response(
        {
            "name": name,
            "role": ", ".join(roles) or "No role",
            "title": next(iter(roles), ""),
            "initials": initials_of(name),
            "isAdmin": user.is_superuser or can_change(user, Area.MASTERS),
            "areas": area_flags(user),
        }
    )


def area_flags(user) -> dict:
    """Purpose:  View and change flags of every area for one user.
    Inputs:   user - the signed-in user.
    Output:   {area: {"view", "change"}}.
    Errors:   none.
    Security: OWASP A01 - flags come from roles.py, the single rule source.
    Scope:    SOW steps 1-6
    """
    # One entry per area.
    return {area.value: {"view": can_view(user, area), "change": can_change(user, area)} for area in Area}
