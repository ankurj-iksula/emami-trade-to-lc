"""Module: financing / Django app registration.
Registers the financing quotation app with Django.
Scope: infra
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
