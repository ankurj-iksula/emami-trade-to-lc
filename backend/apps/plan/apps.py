"""Module: plan / Django app settings.
Scope: ADR-001
"""

from django.apps import AppConfig


class PlanConfig(AppConfig):
    """The LC plan app."""

    # Python path.
    name = "apps.plan"
    # Short label.
    label = "plan"
    # Name in the admin.
    verbose_name = "LC plan"

    def ready(self) -> None:
        """Purpose:  Register the LC plan with the engines.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when registered twice.
        Security: none.
        Scope:    ADR-001
        """
        # Imported here: models are ready only now.
        from apps.plan.wiring import register_plan  # noqa: PLC0415 - Django app start-up

        # Document kind, section and hooks.
        register_plan()
