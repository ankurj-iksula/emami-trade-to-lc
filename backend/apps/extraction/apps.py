"""Module: extraction / Django app registration.
Registers the document extraction app with Django.
Scope: infra
"""

from django.apps import AppConfig


class ExtractionConfig(AppConfig):
    """Where the document extraction app lives."""

    # Package path of the app.
    name = "apps.extraction"
    # Short label used in table names.
    label = "extraction"
    # Title on the admin pages.
    verbose_name = "Document extraction"
