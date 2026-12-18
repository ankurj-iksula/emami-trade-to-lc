"""Module: reports / report schedule and generated file tables.
Reports read the step tables directly. The tables of their own are the report schedule and the list
of generated Excel files, so a file is only ever served by a name this system created.
Scope: SOW step 6 (on-demand and scheduled reports; Q-S6-A07-1: saved for download, never emailed)
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel


class ScheduledReport(TrackedModel):
    """One report that runs on a schedule and is saved in the system for download (not emailed)."""

    # How often it runs.
    class Frequency(models.TextChoices):
        """Run interval."""

        # Every day.
        DAILY = "day", "Daily"
        # Every Monday.
        WEEKLY = "week", "Weekly"
        # First day of the month.
        MONTHLY = "month", "Monthly"

    # Report id from the report catalogue, for example R6.
    report = models.CharField(max_length=12, unique=True)
    # Run interval.
    frequency = models.CharField(max_length=8, choices=Frequency.choices)
    # Time of day to run, "HH:MM" in India time.
    run_at = models.CharField(max_length=5, default="06:00")
    # Users kept from the first design; schedules are never emailed (Q-S6-A07-1).
    recipients = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="scheduled_reports", blank=True
    )
    # Saved filters, for example {"supplier": "3"}.
    filters = models.JSONField(default=dict, blank=True)
    # Switched off schedules do not run.
    is_active = models.BooleanField(default=True)
    # Last time it ran.
    last_run_at = models.DateTimeField(null=True, blank=True)
    # When its last run failed; empty once a run succeeds.
    failed_at = models.DateTimeField(null=True, blank=True)
    # Plain reason of that failure, shown on the Reports screen.
    failure = models.CharField(max_length=300, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "reports_scheduled_report"


class GeneratedReport(TrackedModel):
    """One Excel file the system built, on demand or on a schedule."""

    # Name the user sees and downloads by; unique and made by the system.
    file_name = models.CharField(max_length=100, unique=True)
    # Report id or export view it came from.
    source = models.CharField(max_length=20, db_index=True)
    # Where the file lives in the file store; never sent to the browser.
    blob_path = models.CharField(max_length=500)
    # Who asked for it; empty for a scheduled run.
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    # True when the file holds funding codes or confirmation costs (Q-S6-A06-1).
    restricted = models.BooleanField(default=False)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "reports_generated_report"
        # Newest first.
        ordering = ["-created_at"]
