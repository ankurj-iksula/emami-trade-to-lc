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

    def ready(self) -> None:
        """Purpose:  Register the file kinds this app serves at GET /api/files/{id}.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when a prefix is registered twice.
        Security: each resolver checks access itself.
        Scope:    contract fileUrl
        """
        # Imported here: models are ready only now.
        from apps.mailbox import files  # noqa: PLC0415 - Django app start-up

        # Attachments and uploads.
        files.register_file_kind("att", files.attachment_resolver)
        # Body-only emails.
        files.register_file_kind("eml", files.email_resolver)
