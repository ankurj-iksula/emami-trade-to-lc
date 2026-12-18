"""Module: reports / scheduled reports.
An administrator can schedule a report daily, weekly or monthly at a time of day with fixed filters.
Each run is saved as a file for download from the Reports screen; nothing is emailed (Q-S6-A07-1). The
list of schedules starts empty. run_due_reports() is the background job that makes the due files; a
report that fails is logged and noted on its schedule, and never stops the others.
Scope: BRD S6-A07; default Q-S6-A07-1
"""

import logging
import re

from django.db import transaction
from django.utils import timezone

from apps.core.audit import record_action
from apps.core.errors import AppError, ValidationFailed
from apps.reports.catalog import REPORTS, restricted
from apps.reports.models import GeneratedReport, ScheduledReport
from apps.reports.store import link_of, save_excel

# Job log.
log = logging.getLogger("trade_lc.reports")
# Shown for a failure with no plain message of its own.
FAILED = "The report could not be made. The system tries again every hour."
# Time of day as HH:MM (24 hours).
TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
# Runs listed per report.
RUNS_SHOWN = 10
# Period key of a moment, by frequency: two moments in one period share a key.
PERIOD = {
    "day": timezone.localdate,
    "week": lambda moment: moment.isocalendar()[:2],
    "month": lambda moment: (moment.year, moment.month),
}


def schedule_view(row: ScheduledReport | None) -> dict | None:
    """Purpose:  A schedule in the ReportSchedule shape.
    Inputs:   row - the schedule or None.
    Output:   {"every", "at", "filters"} or None when not scheduled.
    Errors:   none.
    Security: none.
    Scope:    contract Report.schedule
    """
    # Not scheduled.
    if row is None or not row.is_active:
        # None.
        return None
    # Shape.
    return {"every": row.frequency, "at": row.run_at, "filters": row.filters}


def failure_view(row: ScheduledReport | None) -> dict | None:
    """Purpose:  The failure of a schedule's last run, if it failed.
    Inputs:   row - the schedule or None.
    Output:   {"at" ISO time, "message"}, or None when the last run worked or scheduling is off.
    Errors:   none.
    Security: a plain message only; the detail is in the log.
    Scope:    default Q-S6-A07-1
    """
    # Nothing failed.
    if row is None or not (row.is_active and row.failed_at):
        # None.
        return None
    # Shape.
    return {"at": row.failed_at.isoformat(timespec="minutes"), "message": row.failure}


def report_view(report_id: str, readable: bool) -> dict:
    """Purpose:  One report in the Report shape, with its schedule and its last scheduled files.
    Inputs:   report_id - "R1" to "R12"; readable - the user may read the report itself.
    Output:   {"id", "name", "covers", "schedule", "failure", "canRun", "runs"}.
    Errors:   none.
    Security: runs list only scheduled files (made by no user), and none to a user who may not read
              the report; links are file ids.
    Scope:    contract reports()
    """
    # Catalogue entry.
    entry = REPORTS[report_id]
    # Its schedule, if any.
    row = ScheduledReport.objects.filter(report=report_id).first()
    # Last scheduled files.
    files = GeneratedReport.objects.filter(source=report_id, created_by=None)
    # For readers only.
    runs = files[:RUNS_SHOWN] if readable else []
    # Shape.
    return {
        "id": report_id,
        "name": entry.name,
        "covers": entry.covers,
        "schedule": schedule_view(row),
        "failure": failure_view(row),
        "canRun": readable,
        "runs": [{"at": run.created_at.isoformat(timespec="minutes")} | link_of(run) for run in runs],
    }


def clean_schedule(value, clean) -> dict | None:
    """Purpose:  Check a ReportSchedule body.
    Inputs:   value - {"every", "at", "filters"} or None; clean - the report's own filter check.
    Output:   the checked schedule, or None to switch scheduling off.
    Errors:   ValidationFailed for a bad frequency, time or filter.
    Security: OWASP A03 - fixed list, fixed time format, checked filters.
    Scope:    BRD S6-A07
    """
    # Off.
    if value is None:
        # None.
        return None
    # Object with a known frequency and a 24-hour time.
    if (
        not isinstance(value, dict)
        or value.get("every") not in PERIOD
        or not TIME.match(str(value.get("at", "")))
    ):
        # Plain message.
        raise ValidationFailed(
            code="SCHEDULE_INVALID", message="Choose daily, weekly or monthly and a time as HH:MM."
        )
    # Checked schedule.
    return {"every": value["every"], "at": value["at"], "filters": clean(value.get("filters"))}


def save_schedule(report_id: str, schedule: dict | None, user) -> None:
    """Purpose:  Save or switch off the schedule of one report, and audit it.
    Inputs:   report_id - report id; schedule - checked schedule or None; user - who saves.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 audited; the caller checks the administrator right.
    Scope:    BRD S6-A07
    """
    # Values to store; an older failure no longer applies.
    values = {"failed_at": None, "failure": ""} | (
        {"is_active": False}
        if schedule is None
        else {
            "is_active": True,
            "frequency": schedule["every"],
            "run_at": schedule["at"],
            "filters": schedule["filters"],
        }
    )
    # Save and audit together.
    with transaction.atomic():
        # Row for this report.
        row = ScheduledReport.objects.update_or_create(report=report_id, defaults=values)[0]
        # Audit row.
        record_action(user, "REPORT_SCHEDULED", row, f"Changed the schedule of report {report_id}")


def is_due(row: ScheduledReport, now) -> bool:
    """Purpose:  Say whether a schedule should run now.
    Inputs:   row - the schedule; now - local time now.
    Output:   True after its time of day when it has not run in this day, week or month yet.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A07
    """
    # Not before its time of day.
    if now.strftime("%H:%M") < row.run_at:
        # Not yet.
        return False
    # Never run, or last run in an earlier period.
    key = PERIOD[row.frequency]
    # Compare periods in local time.
    return row.last_run_at is None or key(timezone.localtime(row.last_run_at)) != key(now)


def make_file(row: ScheduledReport) -> None:
    """Purpose:  Make the file of one schedule and mark the run.
    Inputs:   row - the schedule of a known report.
    Output:   none.
    Errors:   UpstreamFailed when storage fails; ValidationFailed when its saved filters are not valid
              any more; any error of the report itself.
    Security: files are made by no user; their costs flag follows the report (Q-S6-A06-1).
    Scope:    BRD S6-A07; default Q-S6-A07-1
    """
    # Report entry.
    entry = REPORTS[row.report]
    # All or nothing, so a failed report leaves the database usable for the next one.
    with transaction.atomic():
        # Table; filters saved by an earlier version are checked again.
        table = entry.build(entry.clean(row.filters), None)
        # File made by no user.
        save_excel(row.report, table, None, restricted(entry, None))
        # Mark the run; nothing failed.
        ScheduledReport.objects.filter(pk=row.pk).update(
            last_run_at=timezone.now(), failed_at=None, failure=""
        )


def made(row: ScheduledReport) -> bool:
    """Purpose:  Make one scheduled file; on any failure log it and note it on the schedule.
    Inputs:   row - the schedule.
    Output:   True when the file was made; False when it failed (the schedule stays due).
    Errors:   none; one failing report must never stop the later ones.
    Security: OWASP A09 - the full error goes to the log, a plain message to the screen.
    Scope:    default Q-S6-A07-1
    """
    try:
        # The file.
        make_file(row)
    except Exception as error:  # noqa: BLE001 - failure path: any fault of one report must not stop the rest
        # Full error for support.
        log.exception("Scheduled report %s failed", row.report)
        # Plain message when the error has one.
        message = error.message if isinstance(error, AppError) else FAILED
        # On the schedule, for the Reports screen.
        ScheduledReport.objects.filter(pk=row.pk).update(failed_at=timezone.now(), failure=message[:300])
        # Not made.
        return False
    # Made.
    return True


def run_due_reports() -> int:
    """Purpose:  Background job: make the file of every schedule that is due.
    Inputs:   none.
    Output:   the number of files made.
    Errors:   none; a schedule that fails stays due and runs again on the next call.
    Security: see make_file.
    Scope:    BRD S6-A07; default Q-S6-A07-1 (saved for download, never emailed)
    """
    # Local time now.
    now = timezone.localtime()
    # Due schedules of known reports.
    due = [
        row for row in ScheduledReport.objects.filter(is_active=True, report__in=REPORTS) if is_due(row, now)
    ]
    # Each one by itself.
    return sum(made(row) for row in due)
