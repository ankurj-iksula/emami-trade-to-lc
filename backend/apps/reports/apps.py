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
