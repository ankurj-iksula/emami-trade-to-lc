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

    def ready(self) -> None:
        """Purpose:  Register bank template files ("tpl") at GET /api/files/{id}.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when the prefix is registered twice.
        Security: the resolver checks access itself.
        Scope:    SOW step 5 (bank document set)
        """
        # Imported here: models are ready only now.
        from apps.mailbox.files import register_file_kind  # noqa: PLC0415 - Django app start-up
        from apps.masters.banktemplates import template_resolver  # noqa: PLC0415 - Django app start-up

        # Bank templates.
        register_file_kind("tpl", template_resolver)
