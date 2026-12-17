"""Module: lc / Django app registration.
Registers the lc application app with Django.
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
