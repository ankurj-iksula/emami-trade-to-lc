"""Module: plan / the versions of the LC plan.
Finance sends its plan as an Excel file. Each new version is read by itself; a person is asked only when the
file does not come from finance, or when its columns are not known.
Scope: decisions D31, D43; BRD S4-A02
"""

from django.db import transaction
from django.db.models import Max

from apps.core.api import get_or_404
from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import AppError
from apps.core.providers import file_store
from apps.core.values import record_id
from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment
from apps.plan import columns
from apps.plan.book import open_book
from apps.plan.compare import apply_rows
from apps.plan.hooks import run_finished
from apps.plan.locks import lock_plan
from apps.plan.models import LCLine, PlanChange, PlanVersion
from apps.plan.rows import read_table
from apps.plan.sources import file_of, is_finance, is_ours, origin_of

# Short name.
Status = PlanVersion.Status
# Versions that were in use at some time.
USED = (Status.IN_USE, Status.REPLACED)


def next_number() -> int:
    """Purpose:  The number of the next version.
    Inputs:   none.
    Output:   1, 2, 3 and so on.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # After the highest.
    return (PlanVersion.objects.aggregate(last=Max("number"))["last"] or 0) + 1


def make_version(extraction: Extraction, item: Attachment | None) -> PlanVersion:
    """Purpose:  Store a received plan as the next version.
    Inputs:   extraction; item - its Excel file or None.
    Output:   the version.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Who and when.
    sender, received_at = origin_of(extraction)
    # Stored.
    return PlanVersion.objects.create(
        number=next_number(),
        extraction=extraction,
        filename=getattr(item, "filename", ""),
        path=getattr(item, "blob_path", ""),
        sha256=getattr(item, "sha256", ""),
        sender=sender,
        received_at=received_at,
    )


def reason_by_sender(extraction: Extraction) -> str:
    """Purpose:  Say why the sender of a plan is not enough.
    Inputs:   extraction.
    Output:   one sentence, or "".
    Errors:   none.
    Security: OWASP A01 - a plan changes LC dates and banks, so only finance does it by email; an upload is
              checked by its own right.
    Scope:    decisions D31, D32
    """
    # Uploaded by a person with the right.
    if extraction.email is None or is_finance(extraction.email.sender):
        # Fine.
        return ""
    # A stranger or a colleague.
    who = "a colleague outside finance" if is_ours(extraction.email.sender) else "outside the company"
    # What finance can do.
    return f"It came from {who}. Finance can put it in use here."


def reason_by_file(version: PlanVersion) -> str:
    """Purpose:  Say why a received file must not be read.
    Inputs:   version.
    Output:   one sentence, or "".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The same file before.
    same = PlanVersion.objects.filter(sha256=version.sha256, status__in=USED).first()
    # The one in use.
    current = PlanVersion.objects.filter(status=Status.IN_USE).first()
    # Rules in order.
    rules = (
        (same, f"It is the same file as version {getattr(same, 'number', '')}."),
        (current and current.received_at > version.received_at, "A newer version is already in use."),
    )
    # First one that applies.
    return next((reason for applies, reason in rules if applies), "")


def leave_out(version: PlanVersion, reason: str) -> PlanVersion:
    """Purpose:  Keep a version without using it.
    Inputs:   version; reason - sentence for the screen.
    Output:   the version.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # State and reason.
    version.status, version.reason = Status.NOT_USED, reason[:300]
    # Stored.
    version.save(update_fields=["status", "reason", "updated_at"])
    # History.
    record_action(None, "PLAN_NOT_USED", version, f"Version {version.number} of the LC plan: {reason}")
    # The version.
    return version


@transaction.atomic
def on_lc_plan(extraction: Extraction) -> PlanVersion:
    """Purpose:  Routing handler for an LC plan: store the file as a version and read it.
    Inputs:   extraction.
    Output:   the version.
    Errors:   none.
    Security: OWASP A01 - see reason_by_sender.
    Scope:    decisions D31, D32
    """
    # Nobody else changes the plan now.
    lock_plan()
    # Stored.
    version = make_version(extraction, file_of(extraction))
    # No Excel file, wrong sender or wrong file.
    reason = (
        (reason_by_sender(extraction) or reason_by_file(version))
        if version.path
        else "The email has no Excel file."
    )
    # Not read.
    if reason:
        # Kept.
        return leave_out(version, reason)
    # Read.
    done = try_to_read(version, None)
    # Requests for quotes.
    run_finished(None)
    # The version.
    return done


def try_to_read(version: PlanVersion, user) -> PlanVersion:
    """Purpose:  Read a version completely or not at all.
    Inputs:   version; user - who acts, or None.
    Output:   the version, left out with its reason when a value or the file cannot be used.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Errors a person can understand.
    try:
        # A mistake in one row undoes the rows before it.
        with transaction.atomic():
            # Read.
            return read_version(version, user)
    except AppError as error:  # failure path
        # As it was before the reading.
        version.refresh_from_db()
        # With the reason.
        return leave_out(version, error.message)


def read_version(version: PlanVersion, user) -> PlanVersion:
    """Purpose:  Read a version and put it in use, or let it wait for its columns.
    Inputs:   version; user - who acts, or None.
    Output:   the version.
    Errors:   ValidationFailed when the file cannot be opened or has no LC line.
    Security: none.
    Scope:    decisions D31, D32
    """
    # File and column choice.
    book, saved = open_book(file_store().read(version.path)), columns.saved_columns()
    # The plan in it.
    table = columns.find_table(book, saved) if saved else None
    # Not known which columns or which sheet.
    if table is None:
        # A person says it.
        return wait_for_columns(version, columns.why_waiting(book, saved))
    # Rows.
    reading = read_table(table)
    # An empty plan never replaces a full one.
    if not reading[0]:
        # With the reason.
        return leave_out(version, "No LC line was found below the column titles.")
    # In use.
    apply_rows(version, reading, user)
    # The version.
    return version


def read_or_refuse(version: PlanVersion, user) -> None:
    """Purpose:  Read a version a user asked for.
    Inputs:   version; user.
    Output:   none.
    Errors:   InvalidTransition with the reason when it has no LC line; the choice of the user is then not
              kept.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Read.
    done = read_version(version, user)
    # Nothing in it.
    if done.status == Status.NOT_USED:
        # The reason.
        refuse(done.reason, code="PLAN_EMPTY")


def wait_for_columns(version: PlanVersion, reason: str) -> PlanVersion:
    """Purpose:  Let a version wait until a user says which column is which.
    Inputs:   version; reason - one sentence or "".
    Output:   the version.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # State and reason.
    version.status, version.reason = Status.NEEDS_COLUMNS, reason[:300]
    # Stored.
    version.save(update_fields=["status", "reason", "updated_at"])
    # The version.
    return version


def waiting_version() -> PlanVersion | None:
    """Purpose:  The version that waits for its columns.
    Inputs:   none.
    Output:   the version; None when a newer one is in use.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Newest that counts.
    newest = PlanVersion.objects.exclude(status=Status.NOT_USED).first()
    # Only when it waits.
    return newest if newest and newest.status == Status.NEEDS_COLUMNS else None


def version_to_map(value) -> PlanVersion:
    """Purpose:  The version whose columns a user may choose.
    Inputs:   value - id from the request.
    Output:   the version that waits, or the one in use.
    Errors:   NotFound; InvalidTransition for another version.
    Security: none.
    Scope:    decisions D31, D32
    """
    # By id.
    version = get_or_404(PlanVersion.objects.all(), record_id(value))
    # Waiting, or in use with a wrong choice.
    if version != waiting_version() and version.status != Status.IN_USE:
        # Plain message.
        refuse("The columns of this version cannot be chosen now.", code="PLAN_STATE")
    # Allowed.
    return version


def forget_reading(version: PlanVersion) -> None:
    """Purpose:  Undo the reading of a version before it is read again with other columns.
    Inputs:   version.
    Output:   none; lines that a person already used stay.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Lines that came with this version.
    ids = PlanChange.objects.filter(version=version, result="New line").values("line")
    # Not linked, not changed by a person and without a quote.
    fresh = LCLine.objects.filter(pk__in=ids, trade=None, touched={}, quote=None)
    # Taken out.
    LCLine.objects.filter(pk__in=list(fresh.values_list("pk", flat=True))).update(removed=True)
    # Its change list is made again; the history stays.
    PlanChange.objects.filter(version=version).delete()


def map_columns(body: dict, user) -> str:
    """Purpose:  Action mapColumns: keep which column is which and read the version again.
    Inputs:   body - {version, sheet, headerRow, columns}; user.
    Output:   sentence for the user.
    Errors:   NotFound, InvalidTransition; ValidationFailed for an incomplete choice or titles that are not
              in the sheet.
    Security: OWASP A03 - the choice is checked against the file before it is kept.
    Scope:    decisions D31, D32
    """
    # The version.
    version = version_to_map(body["version"])
    # Sheet and columns.
    sheet, chosen = str(body["sheet"])[:120], columns.check_choice(body["columns"])
    # The file.
    book = open_book(file_store().read(version.path))
    # The titles are there.
    columns.check_sheet(book, sheet, chosen)
    # Kept for later versions, with all sheets the user could choose from.
    columns.save_columns(sheet, body.get("headerRow"), chosen, list(columns.tables_in(book, chosen)))
    # History.
    record_action(user, "PLAN_COLUMNS", version, "Chose the columns of the LC plan")
    # What the old choice made.
    forget_reading(version)
    # Read again.
    read_or_refuse(version, user)
    # For the user.
    return f"Version {version.number} was read: {version.line_count} LC lines."


def use_version(body: dict, user) -> str:
    """Purpose:  Action useVersion: put a version in use that was left out.
    Inputs:   body - {version}; user - of finance.
    Output:   sentence for the user.
    Errors:   NotFound; InvalidTransition when it was not left out; ValidationFailed when the file cannot be
              read.
    Security: OWASP A01 - finance decides on a plan that did not come from finance.
    Scope:    decisions D31, D32
    """
    # By id.
    version = get_or_404(PlanVersion.objects.all(), record_id(body["version"]))
    # Only one that was left out, with a file.
    if version.status != Status.NOT_USED or not version.path:
        # Plain message.
        refuse("This version cannot be put in use.", code="PLAN_STATE")
    # It is the newest from now on.
    old, version.number = version.number, next_number()
    # Stored.
    version.save(update_fields=["number", "updated_at"])
    # History.
    record_action(
        user, "PLAN_CHOSEN", version, f"Put version {old} of the LC plan in use as {version.number}"
    )
    # Read.
    read_or_refuse(version, user)
    # For the user.
    return f"Version {old} is now version {version.number}. {version.reason}".strip()


def detach(extraction: Extraction, _user) -> None:
    """Purpose:  Leave a version out when a user says that its email is no LC plan.
    Inputs:   extraction; _user - not used.
    Output:   none.
    Errors:   InvalidTransition when the version is in use.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Its version.
    version = PlanVersion.objects.filter(extraction=extraction).first()
    # In use.
    if version and version.status == Status.IN_USE:
        # Plain message.
        refuse("This LC plan is in use. A newer version replaces it.", code="PLAN_IN_USE")
    # Waiting.
    if version and version.status == Status.NEEDS_COLUMNS:
        # Not any more.
        leave_out(version, "The email is not an LC plan.")
