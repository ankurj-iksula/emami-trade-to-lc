"""Module: mailbox / Django app registration.
Registers the shared mailbox app with Django.
Scope: infra
"""

from django.apps import AppConfig


class MailboxConfig(AppConfig):
    """Where the shared mailbox app lives."""

    # Package path of the app.
    name = "apps.mailbox"
    # Short label used in table names.
    label = "mailbox"
    # Title on the admin pages.
    verbose_name = "Shared mailbox"
