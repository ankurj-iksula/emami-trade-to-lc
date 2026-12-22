"""Module: core / signed-in walk, the shared parts.
A browser stand-in that signs in on the password page and sends what the screens send (HTTPS, the
site's own origin and the CSRF token), made-up users, and a sandbox: one database transaction that is
always rolled back, with files and mail in a temporary folder. Nothing made in the sandbox stays on
the server, and no email leaves it.
Scope: infra
"""

import secrets
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.db import transaction
from django.http import HttpResponse
from django.test import Client, override_settings

from apps.core import providers
from apps.core.roles import Role
from apps.core.selfcheck import CheckFailed

# Start of every made-up user name.
PREFIX = "self-check-"
# The password page.
SIGN_IN = "/api/auth/login"


def site_name() -> str:
    """Purpose:  The site's own host name, as the browser sends it.
    Inputs:   none.
    Output:   the first plain name in ALLOWED_HOSTS, or "localhost".
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Plain names only; a leading dot or star is a pattern.
    names = [name for name in settings.ALLOWED_HOSTS if name and name[0] not in ".*"]
    # The first one.
    return names[0] if names else "localhost"


def body_of(response: HttpResponse) -> bytes:
    """Purpose:  The bytes of an answer, streamed or not.
    Inputs:   response - a test client answer.
    Output:   the body.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Files are streamed.
    if getattr(response, "streaming", False):
        # Joined.
        return b"".join(response.streaming_content)
    # Plain answer.
    return response.content


class Browser:
    """One signed-in user, sending what the screens send."""

    def __init__(self) -> None:
        """Purpose:  A new browser with no session.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: OWASP A01 - the CSRF check is on, as for a real browser.
        Scope:    infra
        """
        # Host of the site.
        self.site = site_name()
        # Server errors come back as answers, so the walk can name them.
        self.client = Client(enforce_csrf_checks=True, raise_request_exception=False)

    def headers(self) -> dict:
        """Purpose:  The headers a browser on the site sends.
        Inputs:   none.
        Output:   host, origin, referer and the CSRF token.
        Errors:   none.
        Security: OWASP A01 - the same origin check as for a real browser.
        Scope:    infra
        """
        # Token from the cookie, as the screens read it.
        token = self.client.cookies.get("csrftoken")
        # Own site only.
        origin = f"https://{self.site}"
        # All four.
        return {
            "host": self.site,
            "origin": origin,
            "referer": f"{origin}/",
            "x-csrftoken": token.value if token else "",
        }

    def get(self, path: str) -> HttpResponse:
        """Purpose:  Read one address over HTTPS.
        Inputs:   path - the address.
        Output:   the answer.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # One GET.
        return self.client.get(path, secure=True, headers=self.headers())

    def post(self, path: str, body: dict) -> HttpResponse:
        """Purpose:  Send one JSON command over HTTPS.
        Inputs:   path - the address; body - the command.
        Output:   the answer.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # One POST.
        return self.client.post(
            path, body, content_type="application/json", secure=True, headers=self.headers()
        )

    def sign_in(self, user: User, password: str) -> str:
        """Purpose:  Sign in on the password page, or directly when only Microsoft sign-in is on.
        Inputs:   user - the made-up user; password - its password.
        Output:   how the user signed in.
        Errors:   CheckFailed when the page does not sign the user in.
        Security: OWASP A07 - the same page, CSRF token and sign-in limit as for a real user.
        Scope:    infra; D25
        """
        # Microsoft sign-in cannot be walked without a Microsoft user.
        if not settings.PASSWORD_SIGN_IN:
            # Session made directly.
            self.client.force_login(user)
            # Said on the status page.
            return "signed in directly, Microsoft sign-in is not walked"
        # The page sets the CSRF cookie.
        self.get(f"{SIGN_IN}?local=1")
        # The form, as the page sends it.
        form = {"username": user.username, "password": password, "next": "/"} | self.form_token()
        # A redirect means signed in.
        if (
            self.client.post(f"{SIGN_IN}?local=1", form, secure=True, headers=self.headers()).status_code
            != HTTPStatus.FOUND
        ):
            # Plain reason.
            raise CheckFailed(code="SIGN_IN_FAILED", message="Sign-in: the password page did not sign in")
        # Done.
        return "signed in on the password page"

    def form_token(self) -> dict:
        """Purpose:  The CSRF field of the sign-in form.
        Inputs:   none.
        Output:   {"csrfmiddlewaretoken": token}.
        Errors:   none.
        Security: OWASP A01.
        Scope:    infra
        """
        # The token the page set.
        return {"csrfmiddlewaretoken": self.headers()["x-csrftoken"]}


def made_up_user(*roles: Role, superuser: bool = False) -> tuple[User, str]:
    """Purpose:  One made-up user with the roles, and its random password.
    Inputs:   roles - roles to give; superuser - True for an administrator.
    Output:   (user, password); both vanish when the sandbox rolls back.
    Errors:   none.
    Security: OWASP A07 - a long random password that is never shown or kept.
    Scope:    infra
    """
    # Random password.
    password = secrets.token_urlsafe(24)
    # The user.
    user = User.objects.create_user(
        username=f"{PREFIX}{secrets.token_hex(4)}", password=password, is_superuser=superuser
    )
    # Groups made by the role migration.
    user.groups.add(*Group.objects.filter(name__in=[role.value for role in roles]))
    # Both.
    return user, password


def browser_for(*roles: Role, superuser: bool = False) -> Browser:
    """Purpose:  A browser signed in as a new made-up user with the roles.
    Inputs:   roles - roles to give; superuser - True for an administrator.
    Output:   the signed-in browser.
    Errors:   CheckFailed when sign-in fails.
    Security: as made_up_user and Browser.sign_in.
    Scope:    infra
    """
    # New browser.
    browser = Browser()
    # Signed in.
    browser.sign_in(*made_up_user(*roles, superuser=superuser))
    # Ready.
    return browser


def sandbox_settings(folder: Path) -> dict:
    """Purpose:  Settings that keep files and mail of the walk in a temporary folder.
    Inputs:   folder - the temporary folder.
    Output:   setting name to value.
    Errors:   none.
    Security: no email reaches Microsoft 365 and no file reaches Azure during the walk.
    Scope:    infra
    """
    # Local stand-ins under the folder.
    return {
        "MEDIA_ROOT": folder / "media",
        "MAIL_DROP_DIR": folder / "mail",
        "BLOB_STORAGE": settings.BLOB_STORAGE | {"connection_string": ""},
        "GRAPH": dict.fromkeys(settings.GRAPH, ""),
    }


def forget_adapters() -> None:
    """Purpose:  Forget the cached outside adapters, so they are made again for the current settings.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Each cached adapter.
    for adapter in (
        providers.file_store,
        providers.mail_client,
        providers.ai_client,
        providers.document_reader,
    ):
        # Forget it.
        adapter.cache_clear()


@contextmanager
def temporary_folder() -> Iterator[None]:
    """Purpose:  Keep files and mail in a temporary folder that is deleted afterwards.
    Inputs:   none.
    Output:   a context with the sandbox settings.
    Errors:   errors inside pass up.
    Security: as sandbox_settings.
    Scope:    infra
    """
    # Folder and settings.
    with tempfile.TemporaryDirectory() as folder, override_settings(**sandbox_settings(Path(folder))):
        # The work.
        yield


@contextmanager
def fresh_adapters() -> Iterator[None]:
    """Purpose:  Make the outside adapters again for the settings inside, and again after.
    Inputs:   none.
    Output:   a context.
    Errors:   errors inside pass up.
    Security: none.
    Scope:    infra
    """
    # For the settings inside.
    forget_adapters()
    try:
        # The work.
        yield
    finally:
        # For the real settings again.
        forget_adapters()


@contextmanager
def rolled_back() -> Iterator[None]:
    """Purpose:  One database transaction that is always undone.
    Inputs:   none.
    Output:   a context.
    Errors:   errors inside pass up after the rollback.
    Security: none.
    Scope:    infra
    """
    # One transaction.
    with transaction.atomic():
        # The work.
        yield
        # Always undone.
        transaction.set_rollback(True)


@contextmanager
def sandbox() -> Iterator[None]:
    """Purpose:  Run the walk where nothing it makes stays.
    Inputs:   none.
    Output:   a context; inside it every database change is rolled back at the end, and files and mail
              go to a temporary folder.
    Errors:   errors inside pass up after the rollback.
    Security: OWASP A04 - the walk cannot leave made-up users, trades or files behind.
    Scope:    infra
    """
    # Temporary folder, adapters for it, and nothing kept.
    with temporary_folder(), fresh_adapters(), rolled_back():
        # The walk.
        yield
