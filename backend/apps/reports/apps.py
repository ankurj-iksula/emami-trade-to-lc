"""Module: reports / Django app registration.
Registers the mis and reports app with Django.
Scope: infra
"""

from django.apps import AppConfig


class ReportsConfig(AppConfig):
    """Where the mis and reports app lives."""

    # Package path of the app.
    name = "apps.reports"
    # Short label used in table names.
    label = "reports"
    # Title on the admin pages.
    verbose_name = "MIS and reports"

    def ready(self) -> None:
        """Purpose:  Register generated report files ("rep") at GET /api/files/{id}.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when the prefix is registered twice.
        Security: the resolver checks access itself.
        Scope:    SOW step 6 (Excel export)
        """
        # Imported here: models are ready only now.
        from apps.mailbox.files import register_file_kind  # noqa: PLC0415 - Django app start-up
        from apps.reports.store import report_resolver  # noqa: PLC0415 - Django app start-up

        # Generated Excel files.
        register_file_kind("rep", report_resolver)
