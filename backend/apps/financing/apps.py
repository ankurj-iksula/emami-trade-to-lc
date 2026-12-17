"""Module: financing / Django app registration.
Registers the financing quotation app with Django and tells the engines about Step 4 at start-up.
Scope: infra; SOW step 4 (ADR-001)
"""

from django.apps import AppConfig


class FinancingConfig(AppConfig):
    """Where the financing quotation app lives."""

    # Package path of the app.
    name = "apps.financing"
    # Short label used in table names.
    label = "financing"
    # Title on the admin pages.
    verbose_name = "Financing quotation"

    def ready(self) -> None:
        """Purpose:  Register Step 4 with the engines: commands, step rules, document kind, section.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when a command or kind is registered twice.
        Security: none.
        Scope:    SOW step 4; ADR-001
        """
        # Imported here: models are ready only now.
        from apps.financing.wiring import register_step  # noqa: PLC0415 - Django app start-up

        # Everything Step 4 adds.
        register_step()
