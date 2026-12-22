"""Module: tests / server self-check.
The checks pass and fail as they should, one fault never stops the others, and the lines shown on the
public status page hold no setting value and no error text. Values are made up.
Scope: infra
"""

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core import selfcheck
from apps.core.roles import Role

# A made-up setting value that must never be printed.
HIDDEN = "made-up-hidden-value-1"


@pytest.fixture
def working(monkeypatch, settings, tmp_path):
    """A world where the worker and the PDF service answer, with files under a temp folder."""
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path / "media"
    # A PDF service address.
    settings.GOTENBERG_URL = "http://gotenberg.example:3000"
    # The worker runs the job at once.
    monkeypatch.setattr(selfcheck, "async_task", lambda _name, word: word)
    # The saved answer is the word sent.
    monkeypatch.setattr(selfcheck, "result", lambda task_id, wait: task_id)
    # The service gives a PDF.
    monkeypatch.setattr(selfcheck, "to_pdf", lambda _word, _name: b"%PDF-1.7 made up")


def test_all_checks_pass(db, working, make_user):
    """Every check passes and the summary line says so."""
    # One user.
    make_user(Role.TRADE)
    # Run.
    passed, lines = selfcheck.run_all(lambda _text: None)
    # All good.
    assert passed and lines[0] == "CHECKS OK"
    # Each check has its own line.
    assert "Database changes: OK, all applied" in lines and "PDF service: OK, Word to PDF works" in lines


def test_database_counts_users(db, make_user):
    """The database line counts active users and administrators, without names."""
    # One user.
    user = make_user(Role.TRADE)
    # Made an administrator.
    user.is_superuser = True
    # Saved.
    user.save()
    # One of each.
    assert selfcheck.check_database() == "1 active users, 1 administrators"


def test_silent_worker_fails_but_others_run(db, working, monkeypatch):
    """No answer from the worker gives a FAILED line, and the other checks still run."""
    # The worker never answers.
    monkeypatch.setattr(selfcheck, "result", lambda task_id, wait: None)
    # Run.
    passed, lines = selfcheck.run_all(lambda _text: None)
    # Failed, by name.
    assert not passed and lines[0] == "CHECKS FAILED: Background worker"
    # The PDF check still ran.
    assert "PDF service: OK, Word to PDF works" in lines


def test_missing_pdf_service_fails(db, working, settings):
    """Without a PDF service address the LC pack has no PDF, so the check fails."""
    # No address.
    settings.GOTENBERG_URL = ""
    # Failed with a plain reason.
    passed, line = selfcheck.run_one("PDF service", selfcheck.check_pdf, lambda _text: None)
    # The line.
    assert not passed and line == "PDF service: FAILED, the PDF service address is not set"


def test_unknown_error_text_goes_to_log_only(db):
    """The text of an unexpected error goes to the log, never to the public line."""
    # Detail written to the log.
    log = []

    def broken() -> str:
        """A check that fails with a secret in its text."""
        # Unexpected fault.
        raise RuntimeError(f"cannot reach host with password {HIDDEN}")

    # Run it.
    passed, line = selfcheck.run_one("File store", broken, log.append)
    # Public line: the kind only.
    assert not passed and HIDDEN not in line and "RuntimeError" in line
    # Log: the full text.
    assert HIDDEN in log[0]


def test_service_lines_hold_no_values(settings):
    """A filled service says set up, and its values are never printed."""
    # Mailbox settings filled with made-up values.
    settings.GRAPH = {"tenant_id": HIDDEN, "client_id": HIDDEN, "client_secret": HIDDEN, "mailbox": HIDDEN}
    # The lines.
    lines = selfcheck.service_lines()
    # Mailbox set up, nothing secret shown.
    assert "Shared mailbox (Microsoft 365): set up" in lines and HIDDEN not in " ".join(lines)


def test_sample_word_is_a_word_file():
    """The sample for the PDF check is a real Word file."""
    # Word files are zip files.
    assert selfcheck.sample_word().startswith(b"PK")


def test_command_prints_lines_and_fails_on_fault(db, working, monkeypatch, capsys):
    """The command prints the lines and exits with an error when a check failed."""
    # Worker silent.
    monkeypatch.setattr(selfcheck, "result", lambda task_id, wait: None)
    # Fails.
    with pytest.raises(CommandError):
        # Run the command.
        call_command("self_check")
    # Summary printed first.
    assert capsys.readouterr().out.startswith("CHECKS FAILED: Background worker")


def test_echo_gives_the_word_back():
    """The worker job gives the word back."""
    # Same word.
    assert selfcheck.echo("ok") == "ok"
