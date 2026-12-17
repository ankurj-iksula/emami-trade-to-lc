"""Module: vessels / Django app registration.
Registers the vessel nomination app with Django.
Scope: infra
"""

from django.apps import AppConfig


class VesselsConfig(AppConfig):
    """Where the vessel nomination app lives."""

    # Package path of the app.
    name = "apps.vessels"
    # Short label used in table names.
    label = "vessels"
    # Title on the admin pages.
    verbose_name = "Vessel nomination"
