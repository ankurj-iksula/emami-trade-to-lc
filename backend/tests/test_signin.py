"""Module: tests / sign-in (D25).
Password sign-in only where allowed and with a limit on failed tries; Microsoft sign-in only for
existing users of Emami's tenant; admin pages off without DEBUG. Values are made up.
Scope: D25; OWASP A07
"""

import pytest
from django.test import Client

from apps.core.entra import EntraBackend, address_of
from apps.core.roles import Role

# Made-up tenant id.
TENANT = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def person(make_user):
    """A Trade user with a known password and work email."""
    # Made-up user.
    user = make_user(Role.TRADE)
    # Known values.
    user.email, user.username = "test.person@company.example", "test.person"
    # Password for the page.
    user.set_password("right-password-1")
    # Saved.
    user.save()
    # Ready.
    return user


def sign_in(password: str):
    """Post the password page once and return the answer."""
    # Fresh browser.
    return Client().post(
        "/api/auth/login", {"username": "test.person", "password": password, "next": "/trades"}
    )


def test_password_sign_in_returns_to_next(person):
    """A good password signs in and goes back to the screen asked for."""
    # Signed in.
    answer = sign_in("right-password-1")
    # Back to the list.
    assert answer.status_code == 302 and answer["Location"] == "/trades"


def test_five_failures_lock_the_name(person):
    """After five wrong passwords even the right one is refused for 15 minutes."""
    # Five failures.
    for _ in range(5):
        # Wrong.
        sign_in("wrong")
    # Right password, still refused.
    answer = sign_in("right-password-1")
    # Page again, with the lock message.
    assert answer.status_code == 200 and b"Too many failed tries" in answer.content


def test_nothing_set_up_refuses(settings):
    """With neither Microsoft nor password sign-in, the page answers 503."""
    # Both off.
    settings.ENTRA_SIGN_IN, settings.PASSWORD_SIGN_IN = False, False
    # Refused.
    assert Client().get("/api/auth/login").status_code == 503


def test_microsoft_sign_in_keeps_next(settings):
    """With Entra ID set up, the page sends the user to Microsoft with the screen to return to."""
    # Entra on, passwords off.
    settings.ENTRA_SIGN_IN, settings.PASSWORD_SIGN_IN = True, False
    # Ask for a screen.
    answer = Client().get("/api/auth/login?next=/trades/1")
    # Sent on, keeping the path; another host is never kept.
    assert answer.status_code == 302 and "next=/trades/1" in answer["Location"]
    # Another host is dropped.
    assert "evil" not in Client().get("/api/auth/login?next=https://evil.example/")["Location"]


def test_entra_finds_only_existing_users_of_the_tenant(person, settings):
    """The token's work email finds the user; another tenant or an unknown email finds nobody."""
    # Tenant of the app.
    settings.OIDC_TENANT_ID = TENANT
    # Backend.
    backend = EntraBackend()
    # Token claims, address in another case.
    claims = {"tid": TENANT, "preferred_username": "Test.Person@Company.example"}
    # Found.
    assert backend.verify_claims(claims) and list(backend.filter_users_by_claims(claims)) == [person]
    # Other tenant refused.
    assert not backend.verify_claims({**claims, "tid": "another"})
    # Unknown address finds nobody.
    assert not backend.filter_users_by_claims({"tid": TENANT, "email": "nobody@company.example"}).exists()
    # A value without "@" is no address.
    assert address_of({"preferred_username": "no-address"}) == ""


def test_admin_pages_off_without_debug():
    """The Django admin pages do not exist when DEBUG is off."""
    # Not found.
    assert Client().get("/admin/").status_code == 404
