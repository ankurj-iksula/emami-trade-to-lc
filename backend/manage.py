"""Module: entry point / Django command line.
Runs Django management commands (migrate, runserver, qcluster) for the Trade to LC backend.
Scope: infra
"""

import os
import sys


def main() -> None:
    """Purpose:  Run one Django management command from the command line.
    Inputs:   none; the command and its arguments come from sys.argv.
    Output:   none.
    Errors:   ImportError when Django is not installed in the active environment.
    Security: none.
    Scope:    infra
    """
    # Point Django at the project settings unless the caller chose others.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # Import late so a missing Django gives a clear message.
    from django.core.management import execute_from_command_line  # noqa: PLC0415 - Django's standard entry

    # Hand the command line to Django.
    execute_from_command_line(sys.argv)


# Run only when called as a script, never on import.
if __name__ == "__main__":
    # Start the command.
    main()
