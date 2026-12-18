"""Module: reports / report and export endpoints.
GET /reports lists the agreed reports a user may read; POST /reports/{id}/excel and
POST /exports/{view} build an Excel file for the filters given and answer its download link;
PUT /reports/{id}/schedule saves or switches off a schedule (administrators only; the files are for
download only, Q-S6-A07-1).
Scope: BRD S6-A06, S6-A07; contract reports, downloadReport, saveReportSchedule, exportView
"""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.errors import AccessDenied
from apps.core.views import is_admin, require_admin
from apps.reports.catalog import REPORTS, VIEWS, Entry, entry_of, restricted
from apps.reports.schedules import clean_schedule, report_view, save_schedule
from apps.reports.store import link_of, save_excel
from apps.trades.api import require_any_role


def may_read(entry: Entry, user) -> bool:
    """Purpose:  Say whether a user may read a report.
    Inputs:   entry - the report; user - the signed-in user.
    Output:   True when its right check passes.
    Errors:   none.
    Security: OWASP A01 - the same check as the download.
    Scope:    BRD S6-A07
    """
    try:
        # Right check.
        entry.check(user)
    except AccessDenied:  # failure path
        # Not allowed.
        return False
    # Allowed.
    return True


def body_part(data, key: str):
    """Purpose:  Read a body sent either wrapped ({key: value}) or bare.
    Inputs:   data - request body; key - wrapper key ("filters" or "schedule").
    Output:   the inner value.
    Errors:   none.
    Security: the value is checked by the caller.
    Scope:    contract downloadReport, saveReportSchedule, exportView
    """
    # Wrapped object, else the body itself.
    return data[key] if isinstance(data, dict) and key in data else data


def reports_for(user) -> list[dict]:
    """Purpose:  The reports one user sees in the list, in catalogue order.
    Inputs:   user - the signed-in user.
    Output:   list of Report dicts: those the user may read, or all of them for an administrator.
    Errors:   none.
    Security: OWASP A01 - see report_list.
    Scope:    BRD S6-A07; default Q-S6-A07-1
    """
    # Whether this user may read each report.
    listed = [(key, may_read(entry, user)) for key, entry in REPORTS.items()]
    # An administrator sets every schedule.
    admin = is_admin(user)
    # Readable ones, or all.
    return [report_view(key, readable) for key, readable in listed if readable or admin]


@api_view(["GET"])
def report_list(request: Request) -> Response:
    """Purpose:  The agreed reports this user may read, with schedules and scheduled files.
    Inputs:   request - GET.
    Output:   list of Report dicts; an administrator gets every report, to set its schedule.
    Errors:   AccessDenied for a user with neither a role nor the administrator right.
    Security: OWASP A01 - reports the user may not read are left out; for an administrator they are
              listed with canRun false and without their files.
    Scope:    contract reports() -> GET /api/reports; default Q-S6-A07-1
    """
    # A role, or the administrator right of the account itself.
    if not is_admin(request.user):
        # Any role.
        require_any_role(request.user)
    # Screen shape.
    return Response(reports_for(request.user))


def build_file(book: dict, key: str, request: Request) -> Response:
    """Purpose:  Check rights and filters, build one Excel file and answer its link.
    Inputs:   book - REPORTS or VIEWS; key - id from the URL; request - POST with filters.
    Output:   201 with {"fileName", "url"}.
    Errors:   NotFound, AccessDenied, ValidationFailed.
    Security: OWASP A01 right of the report; A03 checked filters and formula-safe cells; A09 audited.
    Scope:    BRD S6-A06
    """
    # Known entry.
    entry = entry_of(book, key)
    # Its right.
    entry.check(request.user)
    # Filters of this report or screen, checked.
    filters = entry.clean(body_part(request.data, "filters"))
    # File.
    row = save_excel(key, entry.build(filters, request.user), request.user, restricted(entry, request.user))
    # Link.
    return Response(link_of(row), status=201)


@api_view(["POST"])
def report_excel(request: Request, report_id: str) -> Response:
    """Purpose:  Build one agreed report as Excel for the filters given.
    Inputs:   request - POST with MisFilters (bare or as {"filters"}); report_id - "R1" to "R12".
    Output:   201 with {"fileName", "url"}.
    Errors:   see build_file.
    Security: see build_file.
    Scope:    contract downloadReport -> POST /api/reports/{id}/excel
    """
    # Shared path.
    return build_file(REPORTS, report_id, request)


@api_view(["POST"])
def export_view(request: Request, view: str) -> Response:
    """Purpose:  Export one screen view to Excel with the filters on screen.
    Inputs:   request - POST with {"filters"}; view - ExportView name.
    Output:   201 with {"fileName", "url"}.
    Errors:   see build_file.
    Security: see build_file.
    Scope:    contract exportView -> POST /api/exports/{view}
    """
    # Shared path.
    return build_file(VIEWS, view, request)


@api_view(["PUT"])
def report_schedule(request: Request, report_id: str) -> Response:
    """Purpose:  Save or switch off the schedule of one report.
    Inputs:   request - PUT with ReportSchedule or null (bare or as {"schedule"}); report_id - report id.
    Output:   the Report dict.
    Errors:   NotFound, AccessDenied, ValidationFailed.
    Security: OWASP A01 administrators only; A03 checked body; A09 audited.
    Scope:    contract saveReportSchedule -> PUT /api/reports/{id}/schedule; default Q-S6-A07-1
    """
    # Administrators only.
    require_admin(request.user)
    # Known report.
    entry = entry_of(REPORTS, report_id)
    # Checked schedule (None switches it off).
    schedule = clean_schedule(body_part(request.data, "schedule"), entry.clean)
    # Save.
    save_schedule(report_id, schedule, request.user)
    # Fresh view.
    return Response(report_view(report_id, may_read(entry, request.user)))
