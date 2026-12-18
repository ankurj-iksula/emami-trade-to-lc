"""Module: core / sign-in for the API.
Microsoft Entra ID sign-in when it is set up; a password page only on a developer machine or a workshop
server (D25), with a limit on failed tries; and the 401 answer the screens expect.
Scope: infra; D25; frontend API_CONTRACT rules 1 to 3
"""

from urllib.parse import quote

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import LoginView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from rest_framework.authentication import SessionAuthentication

from apps.core import signin_limit

# Answer when no way of signing in is set up on this server.
NOT_SET_UP = "Sign-in is not set up on this server. Ask the administrator."
# Answer when Microsoft sign-in worked but the account is not a user of this app.
NOT_A_USER = (
    "Your Microsoft account could not sign in to Trade to LC. Ask the administrator to add your work "
    "email as a user, then try again."
)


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


class LimitedLoginView(LoginView):
    """Password sign-in page that returns only to a local path and stops after too many failed tries."""

    # Small page in core/templates.
    template_name = "core/login.html"
    # A signed-in user goes straight on.
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs) -> HttpResponse:
        """Purpose:  Refuse a locked user name before the password is checked.
        Inputs:   request - the POST with username and password.
        Output:   the page again with the lock message, or the normal sign-in answer.
        Errors:   none.
        Security: OWASP A07 - a locked name is not checked at all, so guessing gets no signal.
        Scope:    D25
        """
        # Locked names stop here.
        if signin_limit.is_locked(signin_limit.name_of(request.POST.get("username"))):
            # Same page, plain message.
            return self.render_to_response(self.get_context_data(locked=True))
        # Normal check.
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form) -> HttpResponse:
        """Purpose:  Count a failed try.
        Inputs:   form - the sign-in form with errors.
        Output:   the page with the error.
        Errors:   none.
        Security: OWASP A07.
        Scope:    D25
        """
        # One more failure for this name.
        signin_limit.record_failure(signin_limit.name_of(form.data.get("username")))
        # Normal answer.
        return super().form_invalid(form)

    def form_valid(self, form) -> HttpResponse:
        """Purpose:  Forget earlier failures after a good sign-in.
        Inputs:   form - the valid form.
        Output:   the redirect to "next".
        Errors:   none.
        Security: none.
        Scope:    D25
        """
        # Fresh count.
        signin_limit.clear(signin_limit.name_of(form.cleaned_data.get("username")))
        # Normal answer.
        return super().form_valid(form)


def next_of(request: HttpRequest) -> str:
    """Purpose:  The local path to return to after sign-in.
    Inputs:   request - the HTTP request with an optional "next".
    Output:   the path, or "/" when it is missing or points elsewhere.
    Errors:   none.
    Security: OWASP A01 - no redirect to another host (open redirect).
    Scope:    API_CONTRACT rule 3
    """
    # As sent.
    wanted = str(request.GET.get("next") or request.POST.get("next") or "/")
    # Only a path on this host.
    safe = wanted.startswith("/") and url_has_allowed_host_and_scheme(wanted, {request.get_host()})
    # Checked value.
    return wanted if safe else "/"


def sign_in(request: HttpRequest) -> HttpResponse:
    """Purpose:  Send the user to Microsoft, or show the password page where it is allowed.
    Inputs:   request - GET with an optional "next", or the password form POST.
    Output:   a redirect to Microsoft, the password page, or 503 when nothing is set up.
    Errors:   none.
    Security: OWASP A07 - password sign-in only with DEBUG or DEMO_SIGN_IN (D25).
    Scope:    D25
    """
    # Microsoft first, unless a user asks for the password page.
    if settings.ENTRA_SIGN_IN and not (settings.PASSWORD_SIGN_IN and request.GET.get("local")):
        # Back to the same screen afterwards.
        return redirect(f"{reverse('oidc_authentication_init')}?next={quote(next_of(request))}")
    # Password page where allowed.
    if settings.PASSWORD_SIGN_IN:
        # With the limit.
        return LimitedLoginView.as_view()(request)
    # Nothing set up: fail safe.
    return render(request, "core/signin_message.html", {"message": NOT_SET_UP}, status=503)


def sign_in_failed(request: HttpRequest) -> HttpResponse:
    """Purpose:  Tell the user that Microsoft sign-in did not give access.
    Inputs:   request - the HTTP request.
    Output:   403 with a plain sentence.
    Errors:   none.
    Security: OWASP A07 - says nothing about which check failed.
    Scope:    D25
    """
    # Same page as the sign-in, with a way back.
    context = {"message": NOT_A_USER, "again": True}
    # Refused.
    return render(request, "core/signin_message.html", context, status=403)


def superuser_only(request: HttpRequest) -> bool:
    """Purpose:  Let only active superusers open the Django admin pages.
    Inputs:   request - the HTTP request.
    Output:   True for an active superuser.
    Errors:   none.
    Security: OWASP A01 - the admin pages exist only with DEBUG on (config/urls.py) and only for them.
    Scope:    D25
    """
    # Both must hold.
    return bool(request.user.is_active and request.user.is_superuser)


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
