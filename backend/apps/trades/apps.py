"""Module: trades / Django app registration.
Registers the trades and contracts app with Django.
Scope: infra
"""

from django.apps import AppConfig


class TradesConfig(AppConfig):
    """Where the trades and contracts app lives."""

    # Package path of the app.
    name = "apps.trades"
    # Short label used in table names.
    label = "trades"
    # Title on the admin pages.
    verbose_name = "Trades and contracts"
