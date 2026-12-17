"""Module: core / seed_demo command.
`python manage.py seed_demo` loads the local demo: users with their roles, masters, and the sample
trade's emails through the real intake. Needs DEMO_PASSWORD, DEMO_SEED_FILE and SAMPLES_DIR in the
environment (backend/.env); the seed file and the samples stay outside the repository.
Scope: tooling (local demo)
"""

import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core import demo
from apps.core.errors import AppError

# Environment values the command needs.
NEEDED = ("DEMO_PASSWORD", "DEMO_SEED_FILE", "SAMPLES_DIR")


class Command(BaseCommand):
    """Load the local demo data."""

    # Shown by manage.py help.
    help = "Load demo users, masters and the sample trade emails (local only)."

    def handle(self, *args, **options) -> None:
        """Purpose:  Run the demo load.
        Inputs:   args, options - unused.
        Output:   none; prints counts.
        Errors:   CommandError when a setting is missing or a step fails.
        Security: local only (DEBUG); the password comes from the environment.
        Scope:    tooling
        """
        # Missing settings.
        missing = [name for name in NEEDED if not os.environ.get(name)]
        # All are needed.
        if missing:
            # Plain message.
            raise CommandError(f"Set {', '.join(missing)} in backend/.env first.")
        try:
            # Every step.
            counts = self.load()
        except AppError as error:  # failure path
            # Plain message.
            raise CommandError(error.message) from error
        # Result line.
        self.stdout.write(self.style.SUCCESS(f"Demo loaded: {counts[0]} users, {counts[1]} new emails read."))

    def load(self) -> tuple[int, int]:
        """Purpose:  Users, masters and emails, in that order.
        Inputs:   none.
        Output:   (users, new emails).
        Errors:   AppError from the demo module.
        Security: see handle.
        Scope:    tooling
        """
        # Local only.
        demo.require_local()
        # Seed file.
        seed = demo.load_seed(Path(os.environ["DEMO_SEED_FILE"]))
        # Users.
        users = demo.add_users(seed["users"], os.environ["DEMO_PASSWORD"])
        # Masters.
        demo.add_masters(seed)
        # Emails through the real intake.
        return users, demo.deliver(seed, Path(os.environ["SAMPLES_DIR"]))
