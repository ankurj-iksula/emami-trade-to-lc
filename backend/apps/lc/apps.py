"""Module: lc / Django app registration.
Registers the lc application app with Django and wires Step 5 into the engines at start-up.
Scope: infra
"""

from django.apps import AppConfig


class LcConfig(AppConfig):
    """Where the lc application app lives."""

    # Package path of the app.
    name = "apps.lc"
    # Short label used in table names.
    label = "lc"
    # Title on the admin pages.
    verbose_name = "LC application"

    def ready(self) -> None:
        """Purpose:  Register Step 5 with the engines: commands, rules, section, file kind.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when a command or file kind is registered twice.
        Security: none.
        Scope:    SOW step 5; ADR-001
        """
        # Imported here: models are ready only now.
        from apps.lc.register import register_step  # noqa: PLC0415 - Django app start-up

        # Wire Step 5.
        register_step()
