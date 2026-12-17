"""Module: tests / shared fixtures.
Users per role, a temporary file store and mail folder, and helpers to drop test emails.
The trade values in these tests are made up for testing; no client document is used.
Scope: tooling
"""

from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime

import pytest
from django.contrib.auth.models import Group, User

from apps.core.roles import Role
from apps.core.storage import LocalFileStore
from apps.extraction.jobs import process_email
from apps.mailbox.dropfolder import DropFolderMailClient
from apps.mailbox.intake import MailIntake


@pytest.fixture
def make_user(db):
    """Purpose:  Factory that creates an active user holding the given roles.
    Inputs:   db - pytest-django database access.
    Output:   function(*roles) -> User.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """

    def build(*roles: Role) -> User:
        """Purpose:  Create one user with the roles.
        Inputs:   roles - roles to give.
        Output:   the saved user.
        Errors:   none.
        Security: test data only.
        Scope:    tooling
        """
        # Name from the roles, numbered when the same roles are asked for twice.
        base = "-".join(role.name.lower() for role in roles) or "nobody"
        # First free name.
        user = User.objects.create_user(
            username=f"{base}{User.objects.filter(username__startswith=base).count() or ''}"
        )
        # Groups made by the role migration.
        user.groups.add(*Group.objects.filter(name__in=[role.value for role in roles]))
        # Ready user.
        return user

    # The factory.
    return build


@pytest.fixture
def mail_world(tmp_path, settings, db):
    """Purpose:  Temporary mail folder, file store and an intake that processes inline.
    Inputs:   tmp_path - pytest temp folder; settings - Django settings fixture; db - database access.
    Output:   dict with "client", "store", "intake", "drop".
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path / "media"
    # Local adapters.
    client, store = DropFolderMailClient(tmp_path / "maildrop"), LocalFileStore(tmp_path / "media")
    # Processing runs inline instead of through the queue.
    intake = MailIntake(client, store, process_email)
    # Clock for the dropped emails so each is newer than the last.
    clock = {"now": datetime(2025, 8, 14, 9, 0, tzinfo=UTC)}

    def drop(subject: str, body: str, files: tuple = ()) -> None:
        """Purpose:  Put one test email into the inbox folder.
        Inputs:   subject, body - email text; files - (name, bytes) pairs.
        Output:   none.
        Errors:   none.
        Security: test data only.
        Scope:    tooling
        """
        # Next minute.
        clock["now"] += timedelta(minutes=1)
        # Plain email.
        message = EmailMessage()
        # Headers.
        message["From"], message["Subject"] = "ops@broker.example", subject
        # Date and id.
        message["Date"], message["Message-ID"] = (
            format_datetime(clock["now"]),
            f"<{clock['now'].timestamp()}@test>",
        )
        # Body.
        message.set_content(body)
        # Files.
        for name, content in files:
            # Binary attachment.
            message.add_attachment(content, maintype="application", subtype="octet-stream", filename=name)
        # Save in the inbox.
        (client.inbox / f"{clock['now'].timestamp()}.eml").write_bytes(message.as_bytes())

    # Everything a test needs.
    return {"client": client, "store": store, "intake": intake, "drop": drop}
