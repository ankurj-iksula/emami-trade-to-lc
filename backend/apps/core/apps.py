"""Module: core / Django app registration.
Registers the core app with Django.
Scope: infra
"""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Purpose:  Tell Django where the core app lives.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    infra
    """

    # Package path of the app.
    name = "apps.core"
    # Short label used in table names.
    label = "core"
