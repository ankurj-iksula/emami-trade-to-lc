"""Module: reports / generated Excel files.
Builds an .xlsx file with the shared Excel engine (formula-safe), stores it through the file store,
records it as a GeneratedReport and answers its download link GET /api/files/rep-<id>. A file is
only ever served by an id this system created; the storage path never leaves the server.
Scope: BRD S6-A06 (Excel export), S6-A07 (scheduled reports saved for download, Q-S6-A07-1)
"""

import secrets
from datetime import UTC, datetime

from django.db import transaction

from apps.core.audit import record_action
from apps.core.engines.excel import to_xlsx
from apps.core.errors import AccessDenied, NotFound
from apps.core.providers import file_store
from apps.core.roles import Area, can_view
from apps.reports.models import GeneratedReport


def file_name_for(source: str) -> str:
    """Purpose:  A new, unique download name for a generated file.
    Inputs:   source - report id or export view, for example "R6" or "mis".
    Output:   for example "R6-20261217-103000-a1b2c3.xlsx".
    Errors:   none.
    Security: made by the system only; never from user text.
    Scope:    BRD S6-A06
    """
    # Time to the second, in UTC.
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    # Random part so two files in one second differ.
    return f"{source}-{stamp}-{secrets.token_hex(3)}.xlsx"


def save_excel(source: str, table: tuple, user, restricted: bool) -> GeneratedReport:
    """Purpose:  Build, store, record and audit one Excel file.
    Inputs:   source - report id or view; table - (title, columns, rows); user - who asked, None for a
              schedule; restricted - the file holds funding codes or confirmation costs.
    Output:   the GeneratedReport row.
    Errors:   UpstreamFailed when storage fails.
    Security: OWASP A03 every cell passes the engine's formula guard; A09 audited.
    Scope:    BRD S6-A06, S6-A07
    """
    # File bytes; the engine turns times into local time.
    content = to_xlsx(*table)
    # Download name.
    name = file_name_for(source)
    # Store, record and audit together.
    with transaction.atomic():
        # Row with the stored path.
        row = GeneratedReport.objects.create(
            file_name=name,
            source=source,
            created_by=user,
            restricted=restricted,
            blob_path=file_store().save("reports", name, content),
        )
        # Audit row.
        record_action(user, "REPORT_EXPORTED", row, f"Exported {table[0]} to Excel")
    # Saved row.
    return row


def link_of(row: GeneratedReport) -> dict:
    """Purpose:  The answer of an export: file name and download link.
    Inputs:   row - the generated file.
    Output:   {"fileName", "url"}.
    Errors:   none.
    Security: the link is the file id, never a storage path.
    Scope:    contract downloadReport / exportView
    """
    # Name and link.
    return {"fileName": row.file_name, "url": f"/api/files/rep-{row.pk}"}


def report_resolver(pk: int, user) -> tuple[str, str, bytes]:
    """Purpose:  Resolve "rep-<pk>" for GET /api/files/{id}: a generated Excel file.
    Inputs:   pk - GeneratedReport id; user - the request user.
    Output:   (file name, Excel type, bytes).
    Errors:   NotFound for a missing file or another user's on-demand file; AccessDenied without the
              MIS view right (scheduled files) or the financing view right (files with costs).
    Security: OWASP A01 - an on-demand file is served to the user who made it; a scheduled file to
              MIS viewers; costs only to financing viewers (Q-S6-A06-1).
    Scope:    BRD S6-A06, S6-A07
    """
    # The file row, if this user may have it.
    row = report_row(pk, user)
    # File parts.
    return row.file_name, XLSX_TYPE, file_store().read(row.blob_path)


def report_row(pk: int, user) -> GeneratedReport:
    """Purpose:  Load a generated file and check the user may have it.
    Inputs:   pk - GeneratedReport id; user - the request user.
    Output:   the row.
    Errors:   NotFound, AccessDenied (see report_resolver).
    Security: OWASP A01.
    Scope:    BRD S6-A06, S6-A07
    """
    # The file row.
    row = GeneratedReport.objects.filter(pk=pk).first()
    # Missing, or someone else's on-demand file: the same answer for both.
    if row is None or row.created_by_id not in (None, user.pk):
        # Not found.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Rights for its kind.
    check_report_access(row, user)
    # Allowed.
    return row


def check_report_access(row: GeneratedReport, user) -> None:
    """Purpose:  Refuse a scheduled file to non-MIS viewers and a file with costs to non-financing viewers.
    Inputs:   row - the generated file; user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01; Q-S6-A06-1.
    Scope:    BRD S6-A06, S6-A07
    """
    # Scheduled files need MIS view; files with costs need financing view.
    if not (can_view(user, Area.MIS) or row.created_by_id) or (
        row.restricted and not can_view(user, Area.FINANCING)
    ):
        # Refuse.
        raise AccessDenied(code="FILE_VIEW_DENIED", message="You do not have access to view this.")


# Excel file type.
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
