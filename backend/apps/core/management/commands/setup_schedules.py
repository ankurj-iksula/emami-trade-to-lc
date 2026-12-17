"""Module: core / setup_schedules command.
`python manage.py setup_schedules` creates or updates the two background timers the background
worker (`manage.py qcluster`) runs: the mailbox poll, every MAILBOX_POLL_MINUTES minutes (default 5),
and the scheduled-report runner, every hour. Safe to run again after every deployment.
Scope: BRD S1-A01 (mail arrives without a click), S6-A07 (scheduled reports)
"""

from django.core.management.base import BaseCommand, CommandError
from django_q.models import Schedule

from config.env import env_text

# Name, job and fixed interval in minutes (None: read from the environment).
TIMERS = (
    ("Mailbox poll", "apps.extraction.jobs.poll_mailbox", None),
    ("Scheduled reports", "apps.reports.schedules.run_due_reports", 60),
)
# Minutes between mailbox polls when MAILBOX_POLL_MINUTES is not set.
DEFAULT_POLL_MINUTES = "5"


def poll_minutes() -> int:
    """Purpose:  The mailbox poll interval from the environment.
    Inputs:   none.
    Output:   minutes, 1 or more.
    Errors:   CommandError when the value is not a whole number of 1 or more.
    Security: none.
    Scope:    BRD S1-A01
    """
    # Setting as text; empty means the default.
    text = env_text("MAILBOX_POLL_MINUTES") or DEFAULT_POLL_MINUTES
    # Whole minutes only.
    if not text.isdigit() or int(text) < 1:
        # Plain message.
        raise CommandError("MAILBOX_POLL_MINUTES must be a whole number of minutes, 1 or more.")
    # Minutes.
    return int(text)


class Command(BaseCommand):
    """Create or update the background timers."""

    # Shown by manage.py help.
    help = "Create or update the mailbox poll and scheduled-report timers."

    def handle(self, *args, **options) -> None:
        """Purpose:  Write one Schedule row per timer.
        Inputs:   args, options - unused.
        Output:   none; prints each timer.
        Errors:   CommandError for a bad poll interval.
        Security: none.
        Scope:    BRD S1-A01, S6-A07
        """
        # One row per timer.
        for name, job, minutes in TIMERS:
            # Interval.
            every = minutes or poll_minutes()
            # Create or update by name.
            Schedule.objects.update_or_create(
                name=name,
                defaults={"func": job, "schedule_type": Schedule.MINUTES, "minutes": every, "repeats": -1},
            )
            # Result line.
            self.stdout.write(f"{name}: every {every} minutes")
