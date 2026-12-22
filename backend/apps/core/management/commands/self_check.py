"""Module: core / self_check command.
`python manage.py self_check` checks the database, its changes, the background worker, the PDF
service and the file store, walks the screens signed in (lc/walk.py), and lists the outside services
that still use their local stand-in. The deploy script runs it after each deploy and shows the lines
on the status page.
Scope: infra
"""

from django.core.management.base import BaseCommand, CommandError

from apps.core.selfcheck import CHECKS, run_all
from apps.lc.walk import walk

# The server checks, then the signed-in walk, which needs the PDF service and the file store.
EVERY_CHECK = (*CHECKS, ("Signed-in walk", walk))


class Command(BaseCommand):
    """Run the server self-check."""

    # Shown by manage.py help.
    help = "Check the database, worker, PDF service, file store and screens; list services not set up."

    def handle(self, *args, **options) -> None:
        """Purpose:  Print one line per check, with a summary line first.
        Inputs:   args, options - unused.
        Output:   none; lines on standard output, details on standard error.
        Errors:   CommandError when a check failed, so the exit code shows it.
        Security: standard output holds no setting value; it is shown on a public page.
        Scope:    infra
        """
        # Run everything; details go to standard error, which only the server log keeps.
        passed, lines = run_all(self.stderr.write, EVERY_CHECK)
        # Each line.
        for line in lines:
            # Standard output.
            self.stdout.write(line)
        # Exit code 1 when something failed.
        if not passed:
            # Short reason.
            raise CommandError("Some checks failed. See the lines above.")
