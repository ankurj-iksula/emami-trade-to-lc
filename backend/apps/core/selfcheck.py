"""Module: core / server self-check.
Checks what the health answer does not: the database, its changes, the background worker, the PDF
service and the file store, and says which outside services still use their local stand-in.
The deploy script runs it after each deploy (`python manage.py self_check`) and shows the lines on the
public status page, so each line holds no setting value and no error text; details go to the log only.
Scope: infra
"""

import io
from collections.abc import Callable, Iterable

from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django_q.tasks import async_task, result
from docx import Document

from apps.core import providers
from apps.core.engines.documents import to_pdf
from apps.core.errors import AppError

# How long to wait for the background worker, in milliseconds.
WORKER_WAIT_MS = 60000
# Word sent to the worker and expected back.
ECHO = "ok"
# Text of the sample Word file and of the sample stored file.
SAMPLE_TEXT = "Trade to LC self-check"


class CheckFailed(AppError):
    """Purpose:  One check found a problem; the message is safe for the public status page.
    Inputs:   code - stable code; message - plain text without setting values.
    Output:   none.
    Errors:   none.
    Security: OWASP A10 - holds no secret and no stack detail.
    Scope:    infra
    """


def echo(word: str) -> str:
    """Purpose:  The job the worker check sends: give the word back.
    Inputs:   word - any text.
    Output:   the same text.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Same word back, so the check knows the worker ran it.
    return word


def check_database() -> str:
    """Purpose:  Read the users table, to prove the database answers.
    Inputs:   none.
    Output:   how many active users and administrators there are.
    Errors:   database errors pass up to run_one.
    Security: counts only; no names.
    Scope:    infra
    """
    # Users who may sign in.
    active = User.objects.filter(is_active=True).count()
    # Administrators among them.
    admins = User.objects.filter(is_active=True, is_superuser=True).count()
    # Short summary.
    return f"{active} active users, {admins} administrators"


def check_migrations() -> str:
    """Purpose:  Make sure every database change of this version is applied.
    Inputs:   none.
    Output:   "all applied".
    Errors:   CheckFailed when some are missing.
    Security: none.
    Scope:    infra
    """
    # Reads the applied changes from the database.
    executor = MigrationExecutor(connection)
    # Changes still to apply.
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    # Any left is a fault.
    if plan:
        # Count only.
        raise CheckFailed(code="MIGRATIONS_MISSING", message=f"{len(plan)} database changes are not applied")
    # Done.
    return "all applied"


def check_worker() -> str:
    """Purpose:  Send one small job to the background worker and wait for its answer.
    Inputs:   none.
    Output:   "answers".
    Errors:   CheckFailed when no answer comes in time.
    Security: the job only echoes a fixed word.
    Scope:    infra
    """
    # Queue the job.
    task_id = async_task("apps.core.selfcheck.echo", ECHO)
    # Wait for the result the worker saves.
    answer = result(task_id, wait=WORKER_WAIT_MS)
    # Missing or wrong answer.
    if answer != ECHO:
        # Plain message; mail reading and sending wait for this worker.
        raise CheckFailed(code="WORKER_SILENT", message="no answer within 60 seconds")
    # Done.
    return "answers"


def sample_word() -> bytes:
    """Purpose:  Make a one-line Word file for the PDF check.
    Inputs:   none.
    Output:   the .docx bytes.
    Errors:   none.
    Security: fixed text only.
    Scope:    infra
    """
    # Empty document.
    document = Document()
    # One line of fixed text.
    document.add_paragraph(SAMPLE_TEXT)
    # In memory.
    out = io.BytesIO()
    # Write the file.
    document.save(out)
    # Bytes.
    return out.getvalue()


def check_pdf() -> str:
    """Purpose:  Turn a sample Word file into PDF through the PDF service.
    Inputs:   none.
    Output:   "Word to PDF works".
    Errors:   CheckFailed when the service is not set or gives no PDF; UpstreamFailed when it fails.
    Security: sample text only; nothing from a trade.
    Scope:    infra, D19 (Word and PDF per bank form)
    """
    # Without the service the LC pack has no PDF files.
    if not settings.GOTENBERG_URL:
        # Plain message.
        raise CheckFailed(code="PDF_NOT_SET", message="the PDF service address is not set")
    # Convert.
    pdf = to_pdf(sample_word(), "self-check.docx") or b""
    # Every PDF starts with this mark.
    if not pdf.startswith(b"%PDF"):
        # Plain message.
        raise CheckFailed(code="PDF_WRONG", message="the PDF service did not give a PDF")
    # Done.
    return "Word to PDF works"


def check_files() -> str:
    """Purpose:  Save a small file in the file store and read it back.
    Inputs:   none.
    Output:   "save and read work".
    Errors:   CheckFailed when the file read back differs; store errors pass up.
    Security: fixed text only.
    Scope:    infra
    """
    # The store the app uses.
    store = providers.file_store()
    # Fixed content; the same name each time, so only one file is ever kept.
    content = SAMPLE_TEXT.encode()
    # Save.
    path = store.save("self-check", "check.txt", content)
    # Read back and compare.
    if store.read(path) != content:
        # Plain message.
        raise CheckFailed(code="FILES_DIFFER", message="the file read back is different")
    # Done.
    return "save and read work"


# Each check with the name shown on the status page.
CHECKS: tuple[tuple[str, Callable[[], str]], ...] = (
    ("Database", check_database),
    ("Database changes", check_migrations),
    ("Background worker", check_worker),
    ("PDF service", check_pdf),
    ("File store", check_files),
)


def public_reason(error: Exception) -> str:
    """Purpose:  A reason that is safe on the public status page.
    Inputs:   error - what the check raised.
    Output:   the safe message of our own errors, otherwise only the kind of error.
    Errors:   none.
    Security: OWASP A10 - error text can hold addresses or values, so it never goes public.
    Scope:    infra
    """
    # Our own errors carry a safe message.
    if isinstance(error, AppError):
        # Safe text.
        return error.message
    # Anything else: the kind only; the detail goes to the log.
    return f"{type(error).__name__}, see the deploy log"


def run_one(name: str, check: Callable[[], str], log: Callable[[str], None]) -> tuple[bool, str]:
    """Purpose:  Run one check without letting a fault stop the others.
    Inputs:   name - shown name; check - the check; log - writes detail to the server log.
    Output:   (passed, the line for the status page).
    Errors:   none; every fault becomes a FAILED line.
    Security: detail only to the log, never to the line.
    Scope:    infra
    """
    try:
        # Passed.
        return True, f"{name}: OK, {check()}"
    except Exception as error:  # failure path  # noqa: BLE001 - every fault is reported and the rest still run
        # Full detail for the person reading the log.
        log(f"{name}: {type(error).__name__}: {getattr(error, 'message', '') or error}")
        # Safe line.
        return False, f"{name}: FAILED, {public_reason(error)}"


def service_lines() -> list[str]:
    """Purpose:  Say which outside services are set up and which still use the local stand-in.
    Inputs:   none.
    Output:   one line per service.
    Errors:   none.
    Security: says only set up or not; never a value.
    Scope:    infra
    """
    # Name and whether its settings are filled.
    services = (
        ("Shared mailbox (Microsoft 365)", providers.is_filled(settings.GRAPH)),
        ("Reading emails with AI (Azure OpenAI)", providers.is_filled(settings.AZURE_OPENAI)),
        (
            "Reading PDF files (Azure Document Intelligence)",
            providers.is_filled(settings.DOCUMENT_INTELLIGENCE),
        ),
        ("File store in Azure", bool(settings.BLOB_STORAGE["connection_string"])),
        ("Microsoft sign-in", settings.ENTRA_SIGN_IN),
    )
    # One line each.
    return [
        f"{name}: {'set up' if ready else 'not set up, the local stand-in is used'}"
        for name, ready in services
    ]


def summary_of(failed: list[str]) -> str:
    """Purpose:  The first line of the status page.
    Inputs:   failed - names of the failed checks.
    Output:   "CHECKS OK", or "CHECKS FAILED: " with the names.
    Errors:   none.
    Security: names only.
    Scope:    infra
    """
    # One short line.
    return f"CHECKS FAILED: {', '.join(failed)}" if failed else "CHECKS OK"


def run_all(log: Callable[[str], None], checks: Iterable = CHECKS) -> tuple[bool, list[str]]:
    """Purpose:  Run every check and add the service lines and a summary line.
    Inputs:   log - writes detail to the server log; checks - (name, check) pairs.
    Output:   (all passed, the lines for the status page).
    Errors:   none.
    Security: see run_one and service_lines.
    Scope:    infra
    """
    # Result per check.
    results = [run_one(name, check, log) for name, check in checks]
    # Names of the failed checks.
    failed = [line.split(":")[0] for passed, line in results if not passed]
    # Summary first, so it is easy to find; then the checks, then the services.
    return not failed, [summary_of(failed), *(line for _, line in results), *service_lines()]
