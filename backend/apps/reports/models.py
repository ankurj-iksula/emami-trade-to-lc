"""Module: reports / scheduled report table.
Reports read the step tables directly; the only table of their own is the report schedule.
Scope: SOW step 6 (scheduled reports)
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel


class ScheduledReport(TrackedModel):
    """One report emailed on a schedule to named Emami users."""

    # Reports the MIS module can produce.
    class Report(models.TextChoices):
        """Which report."""

        # Consolidated view across steps 1-5.
        CONSOLIDATED = "consolidated", "Consolidated trade to LC"
        # Supplier-wise statistics.
        SUPPLIER = "supplier", "Supplier-wise"
        # Bank-wise LC distribution.
        BANK = "bank", "Bank-wise"

    # How often it runs.
    class Frequency(models.TextChoices):
        """Run interval."""

        # Every day.
        DAILY = "daily", "Daily"
        # Every Monday.
        WEEKLY = "weekly", "Weekly"
        # First day of the month.
        MONTHLY = "monthly", "Monthly"

    # Report to produce.
    report = models.CharField(max_length=12, choices=Report.choices)
    # Run interval.
    frequency = models.CharField(max_length=8, choices=Frequency.choices)
    # Users who receive it; only application users, never free addresses.
    recipients = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="scheduled_reports")
    # Saved filters, for example {"supplier": 3}.
    filters = models.JSONField(default=dict, blank=True)
    # Switched off schedules do not run.
    is_active = models.BooleanField(default=True)
    # Last time it ran.
    last_run_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "reports_scheduled_report"
