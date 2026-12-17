"""Module: mailbox / local mail folder adapter.
Stand-in for Graph on a developer machine: reads .eml files from maildrop/inbox and writes sent
mail as .eml files to maildrop/outbox. Same methods as GraphMailClient. Never used in Azure.
Scope: infra (local development and tests)
"""

from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path

from apps.core.storage import sha256_of
from apps.mailbox.messages import MailFile, MailMessage, OutgoingMail


class DropFolderMailClient:
    """Mail adapter that uses two local folders instead of a mailbox."""

    def __init__(self, root: Path) -> None:
        """Purpose:  Create the inbox and outbox folders if missing.
        Inputs:   root - the maildrop folder.
        Output:   none.
        Errors:   none beyond disk errors.
        Security: none.
        Scope:    infra
        """
        # Folder read as the inbox.
        self.inbox = root / "inbox"
        # Folder written as Sent Items.
        self.outbox = root / "outbox"
        # Both exist after start-up.
        for folder in (self.inbox, self.outbox):
            # Create on first use.
            folder.mkdir(parents=True, exist_ok=True)

    def fetch_since(self, since: datetime) -> list[MailMessage]:
        """Purpose:  Read every .eml file received after a time, oldest first.
        Inputs:   since - time of the newest email already stored.
        Output:   list of messages.
        Errors:   none; unreadable files are skipped by the parser's lenient policy.
        Security: none.
        Scope:    infra
        """
        # Parse every file in the inbox.
        messages = [parse_eml(path) for path in sorted(self.inbox.glob("*.eml"))]
        # Keep the new ones, oldest first, like Graph.
        return sorted(
            (item for item in messages if item.received_at > since), key=lambda item: item.received_at
        )

    def send(self, mail: OutgoingMail) -> None:
        """Purpose:  Write one outgoing email as an .eml file in the outbox.
        Inputs:   mail - recipients, subject, body and files.
        Output:   none.
        Errors:   none beyond disk errors.
        Security: none.
        Scope:    infra
        """
        # Build a normal email.
        message = EmailMessage()
        # Header lines.
        message["To"], message["Subject"] = ", ".join(mail.to), mail.subject
        # Body text.
        message.set_content(mail.body_text)
        # Each file as an attachment.
        for item in mail.files:
            # Generic binary type is enough for a local copy.
            message.add_attachment(
                item.content, maintype="application", subtype="octet-stream", filename=item.name
            )
        # File name from the time so outbox files sort in send order.
        name = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f") + ".eml"
        # Save the email.
        (self.outbox / name).write_bytes(message.as_bytes())


def parse_eml(path: Path) -> MailMessage:
    """Purpose:  Turn one .eml file into a MailMessage.
    Inputs:   path - the .eml file.
    Output:   the message with its files.
    Errors:   none; missing headers get safe defaults.
    Security: attachments are read as bytes only, never opened or run.
    Scope:    infra
    """
    # Raw bytes of the file.
    raw = path.read_bytes()
    # Parse with the modern policy so attachments and bodies decode correctly.
    message = BytesParser(policy=policy.default).parsebytes(raw)
    # Plain text body, or empty.
    body = message.get_body(preferencelist=("plain",))
    # Field-by-field copy; the file hash stands in for a missing Message-ID.
    return MailMessage(
        message_id=header(message, "Message-ID", sha256_of(raw)),
        conversation_id=header(message, "Thread-Index", ""),
        sender=header(message, "From", ""),
        subject=header(message, "Subject", ""),
        received_at=received_time(message, path),
        body_text=body.get_content() if body else "",
        files=tuple(attached_files(message)),
    )


def header(message, name: str, default: str) -> str:
    """Purpose:  Read one header of a parsed email as text.
    Inputs:   message - parsed email; name - header name; default - value when missing.
    Output:   the header text or the default.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Missing or empty headers take the default.
    return str(message.get(name) or default)


def received_time(message, path: Path) -> datetime:
    """Purpose:  Read the email's date, or fall back to the file's time.
    Inputs:   message - parsed email; path - the .eml file.
    Output:   a time with a time zone.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Date header when present.
    header = message.get("Date")
    # The file's change time otherwise.
    return parsedate_to_datetime(str(header)) if header else datetime.fromtimestamp(path.stat().st_mtime, UTC)


def attached_files(message) -> list[MailFile]:
    """Purpose:  List the attached files of a parsed email.
    Inputs:   message - parsed email.
    Output:   the files with their bytes.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Every part marked as an attachment.
    return [
        MailFile(
            part.get_filename() or "attachment", part.get_content_type(), part.get_payload(decode=True) or b""
        )
        for part in message.iter_attachments()
    ]
