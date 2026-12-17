"""Module: masters / Django app registration.
Registers the master data app with Django.
Scope: infra
"""

from django.apps import AppConfig


class MastersConfig(AppConfig):
    """Purpose:  Tell Django where the master data app lives.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    infra
    """

    # Package path of the app.
    name = "apps.masters"
    # Short label used in table names.
    label = "masters"
    # Title on the admin pages.
    verbose_name = "Master data"
