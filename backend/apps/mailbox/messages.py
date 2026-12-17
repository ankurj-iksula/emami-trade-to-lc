"""Module: mailbox / mail message shapes.
Plain data shapes every mail adapter returns or accepts, so the intake and send logic never sees
Graph JSON or .eml parsing details.
Scope: SOW steps 1-5 (mail intake), D17 (outbound email)
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class MailFile:
    """One attached file."""

    # File name as sent.
    name: str
    # MIME type as sent.
    content_type: str
    # File bytes.
    content: bytes


@dataclass(frozen=True)
class MailMessage:
    """One email read from the mailbox."""

    # Unique id from the mail source.
    message_id: str
    # Thread id from the mail source.
    conversation_id: str
    # Sender address.
    sender: str
    # Subject line.
    subject: str
    # Time received.
    received_at: datetime
    # Plain text body.
    body_text: str
    # Attached files.
    files: tuple[MailFile, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class OutgoingMail:
    """One email to send from the shared mailbox."""

    # Recipient addresses.
    to: tuple[str, ...]
    # Subject line.
    subject: str
    # Plain text body.
    body_text: str
    # Files to attach.
    files: tuple[MailFile, ...] = field(default_factory=tuple)
