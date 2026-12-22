"""Module: tests / signed-in walk of the self-check.
The walk signs in on the password page, opens every screen, makes every Excel file and takes a made-up
LC pack to its LC number; it names the step that fails, and leaves no user, trade or file behind.
Scope: infra
"""

import pytest
from django.contrib.auth.models import User

from apps.core.roles import Role
from apps.core.selfcheck import CheckFailed
from apps.core.walk import Browser, made_up_user, sandbox
from apps.lc import generate
from apps.lc import walk as lc_walk
from apps.masters.models import Bank
from apps.trades.models import Trade


@pytest.fixture
def files(settings, tmp_path):
    """Real files under a temp folder that the walk must not touch."""
    # The real media folder of this test.
    settings.MEDIA_ROOT = tmp_path / "media"
    # Made, and empty.
    settings.MEDIA_ROOT.mkdir()
    # The folder.
    return settings.MEDIA_ROOT


@pytest.fixture
def pdf_service(monkeypatch):
    """The PDF service gives a PDF."""
    # Made-up PDF.
    monkeypatch.setattr(generate, "to_pdf", lambda _word, _name: b"%PDF-1.7 made up")


def counts() -> tuple[int, int, int]:
    """Users, trades and banks in the database."""
    # Three counts.
    return User.objects.count(), Trade.objects.count(), Bank.objects.count()


def test_walk_passes_and_leaves_nothing(db, files, pdf_service):
    """The whole walk passes, and no user, trade, bank or file stays."""
    # Before.
    before = counts()
    # Walk.
    line = lc_walk.walk()
    # Every part done.
    assert line.startswith("signed in, 16 screens open, 17 Excel files made, Word and PDF made")
    # Nothing stays.
    assert counts() == before and not any(files.iterdir())


def test_missing_pdf_is_named(db, files, settings):
    """Without the PDF service the walk names the missing PDF file."""
    # No service.
    settings.GOTENBERG_URL = ""
    # Fails.
    with pytest.raises(CheckFailed) as caught:
        # Walk.
        lc_walk.walk()
    # Named.
    assert caught.value.message == "LC pack: the PDF file was not made"


def test_failed_screen_is_named(db, files, pdf_service, monkeypatch):
    """A screen address that does not open is named on the status line."""
    # One address too many.
    monkeypatch.setattr(lc_walk, "SCREENS", (*lc_walk.SCREENS, "/api/nothing-here"))
    # Fails.
    with pytest.raises(CheckFailed) as caught:
        # Walk.
        lc_walk.walk()
    # Named.
    assert caught.value.message == "Screens: /api/nothing-here gave 404"


def test_wrong_password_does_not_sign_in(db):
    """The password page refuses a wrong password, so the walk proves the real check."""
    # A made-up user.
    user, _password = made_up_user(Role.TRADE)
    # Refused.
    with pytest.raises(CheckFailed) as caught:
        # Wrong password.
        Browser().sign_in(user, "not-the-password")
    # Named.
    assert caught.value.code == "SIGN_IN_FAILED"


def test_post_without_csrf_token_is_refused(db):
    """The walk's browser keeps the CSRF check on, as a real browser meets it."""
    # Signed in.
    browser = Browser()
    # A made-up user.
    browser.sign_in(*made_up_user(Role.TRADE))
    # Without the token.
    answer = browser.client.post("/api/exports/trades", {}, content_type="application/json", secure=True)
    # Refused.
    assert answer.status_code == 403


def test_sandbox_rolls_back_on_error(db, files):
    """A failure inside the sandbox leaves nothing behind either."""
    # Before.
    before = counts()
    # Fails half way.
    with pytest.raises(RuntimeError), sandbox():
        # A user.
        made_up_user(Role.TRADE)
        # Then the failure.
        raise RuntimeError("half way")
    # Nothing stays.
    assert counts() == before
