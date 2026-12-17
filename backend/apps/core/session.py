"""Module: core / sign-in for the API.
Session sign-in for local development (Django login page) and the 401 answer the screens expect.
In production Entra ID (OIDC) replaces the login page; the session cookie stays the same.
Scope: infra; frontend API_CONTRACT rules 1 to 3
"""

from django.contrib.auth import logout
from django.contrib.auth.views import LoginView
from django.http import HttpRequest, HttpResponse
from django.views.decorators.http import require_POST
from rest_framework.authentication import SessionAuthentication


class SessionWith401(SessionAuthentication):
    """Session sign-in that answers 401 (not 403) to a request with no session, so the screen signs in."""

    def authenticate_header(self, request) -> str:
        """Purpose:  Name the sign-in scheme so DRF answers 401 instead of 403.
        Inputs:   request - the HTTP request.
        Output:   the scheme name.
        Errors:   none.
        Security: OWASP A07 - the screen is sent to sign-in, never shown data.
        Scope:    API_CONTRACT rule 3
        """
        # Any non-empty value makes DRF use 401.
        return "Session"


class SafeLoginView(LoginView):
    """Django sign-in page that only returns to a local path after sign-in."""

    # Small page in core/templates.
    template_name = "core/login.html"
    # Ignore "next" values that point to another host.
    redirect_authenticated_user = True


@require_POST
def sign_out(request: HttpRequest) -> HttpResponse:
    """Purpose:  End the session.
    Inputs:   request - the HTTP request (POST with the CSRF token).
    Output:   204 with no body.
    Errors:   none.
    Security: OWASP A07 - POST only, so a link cannot sign a user out.
    Scope:    infra
    """
    # Clears the session and its cookie.
    logout(request)
    # Nothing to return.
    return HttpResponse(status=204)
