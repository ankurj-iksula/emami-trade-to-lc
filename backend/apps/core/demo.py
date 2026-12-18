"""Module: core / local demo data.
Loads a demo seed file that lives OUTSIDE the repository (users, masters and the sample trade's
emails) and puts the emails through the real intake pipeline, so the local application shows a
trade the way it arrives in production. Client documents are read from their own folder and never
copied into the repository. Works only with DEBUG on.
Scope: tooling (local demo); D23 (overnight build runs end to end locally)
"""

import json
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, User

from apps.core.errors import ValidationFailed
from apps.core.providers import file_store, mail_client
from apps.extraction.jobs import process_email
from apps.mailbox.intake import MailIntake
from apps.masters.models import Bank, Commodity, Port, Supplier

# Time the first demo email arrives (the sample TC arrived 14 Aug 2025, 17:28 India time).
START = datetime(2025, 8, 14, 11, 58, tzinfo=UTC)


def require_local() -> None:
    """Purpose:  Refuse to load demo data outside a developer machine.
    Inputs:   none.
    Output:   none.
    Errors:   ValidationFailed when DEBUG is off.
    Security: OWASP A05 - demo users with a shared password never reach a real server.
    Scope:    tooling
    """
    # Developer machines only.
    if not settings.DEBUG:
        # Plain message.
        raise ValidationFailed(code="DEMO_NOT_LOCAL", message="Demo data loads only with DJANGO_DEBUG=true.")


def load_seed(path: Path) -> dict:
    """Purpose:  Read the demo seed file.
    Inputs:   path - the JSON file outside the repository.
    Output:   the seed dict.
    Errors:   ValidationFailed when the file is missing.
    Security: none.
    Scope:    tooling
    """
    # File must exist.
    if not path.is_file():
        # Plain message.
        raise ValidationFailed(code="DEMO_SEED_MISSING", message=f"Demo seed file not found: {path}")
    # Parsed JSON.
    return json.loads(path.read_text(encoding="utf-8"))


def add_users(rows: list[dict], password: str) -> int:
    """Purpose:  Create or update the demo users with their roles.
    Inputs:   rows - user rows; password - the local demo password from the environment.
    Output:   number of users.
    Errors:   none.
    Security: the password comes from DEMO_PASSWORD, never from the repository.
    Scope:    tooling
    """
    # One user per row.
    for row in rows:
        # Create or find.
        user, _ = User.objects.get_or_create(username=row["username"])
        # Names, email and admin flag.
        user.first_name, user.last_name = row["first"], row["last"]
        # Company address form required by the admin screens.
        user.email = f"{row['username']}@emamiagrotech.com"
        # Admin flag.
        user.is_superuser = user.is_staff = bool(row.get("superuser"))
        # Local password.
        user.set_password(password)
        # Save.
        user.save()
        # Roles.
        user.groups.set(Group.objects.filter(name__in=row["roles"]))
    # Count.
    return len(rows)


def supplier_defaults(row: dict) -> dict:
    """Purpose:  The stored values of one demo supplier, with its 46A and 47A lists when the seed has them.
    Inputs:   row - one supplier row of the seed file.
    Output:   field values for Supplier.
    Errors:   KeyError when the row has no name or country.
    Security: local only (DEBUG); the seed file lives outside the repository.
    Scope:    tooling; D26
    """
    # Lists are stored one entry per line.
    return {
        "country": row["country"],
        "short_name": row.get("short", ""),
        "documents_46a": "\n".join(row.get("documents", [])),
        "conditions_47a": "\n".join(row.get("conditions", [])),
    }


def add_masters(seed: dict) -> None:
    """Purpose:  Create the demo masters: banks, suppliers, commodities and ports.
    Inputs:   seed - the seed dict.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    tooling
    """
    # Banks by name.
    for row in seed["banks"]:
        # Create once.
        Bank.objects.get_or_create(
            name=row["name"], defaults={"branch": row.get("country", ""), "short_name": row.get("short", "")}
        )
    # Suppliers by name.
    for row in seed["suppliers"]:
        # Create once.
        Supplier.objects.get_or_create(name=row["name"], defaults=supplier_defaults(row))
    # Commodities by HS code.
    for row in seed["commodities"]:
        # Create once.
        Commodity.objects.get_or_create(hs_code=row["hs"], defaults={"description": row["name"]})
    # Ports by name.
    for row in seed["ports"]:
        # Create once.
        Port.objects.get_or_create(name=row["name"], defaults={"kind": row["type"].lower()})


def sample_file(samples: Path, relative: str) -> tuple[str, bytes]:
    """Purpose:  Read one sample document named in the seed file.
    Inputs:   samples - the sample folder; relative - the path inside it.
    Output:   (file name, bytes).
    Errors:   ValidationFailed when the path leaves the sample folder or the file is missing.
    Security: OWASP A01 - path traversal: only files inside the sample folder are read.
    Scope:    tooling
    """
    # Resolved path.
    path = (samples / relative).resolve()
    # Must stay inside the sample folder and exist.
    if not path.is_relative_to(samples.resolve()) or not path.is_file():
        # Plain message.
        raise ValidationFailed(code="DEMO_FILE_MISSING", message=f"Sample file not found: {relative}")
    # Name and bytes.
    return path.name, path.read_bytes()


def arrival(row: dict) -> datetime:
    """Purpose:  The time a demo email arrived.
    Inputs:   row - a seed row with "arrives" (ISO time with its zone), or "minutes_after_start".
    Output:   the arrival time, with its time zone.
    Errors:   KeyError when the row has neither; ValueError when "arrives" is not an ISO time.
    Security: local only (DEBUG); the seed file lives outside the repository.
    Scope:    tooling; D26
    """
    # A row with its own time belongs to a trade with current dates.
    if "arrives" in row:
        # ISO time, for example 2026-12-14T10:05:00+05:30.
        return datetime.fromisoformat(row["arrives"])
    # Otherwise the sample trade's clock.
    return START + timedelta(minutes=row["minutes_after_start"])


def demo_email(row: dict, index: int, samples: Path) -> bytes:
    """Purpose:  Build one demo email from a seed row, with its sample files attached.
    Inputs:   row - the email row; index - its position (for a stable Message-ID); samples - folder.
    Output:   the .eml bytes.
    Errors:   ValidationFailed from sample_file.
    Security: none.
    Scope:    tooling
    """
    # Plain email.
    message = EmailMessage()
    # Headers.
    message["From"], message["To"], message["Subject"] = (
        row["from"],
        "trade.mailbox@emamiagrotech.com",
        row["subject"],
    )
    # Stable id, so a second run stores nothing twice.
    message["Message-ID"] = f"<demo-{index}@trade-lc.local>"
    # Arrival time.
    message["Date"] = format_datetime(arrival(row))
    # Body.
    message.set_content(row["body"])
    # Sample files.
    for name, content in (sample_file(samples, relative) for relative in row["files"]):
        # Binary attachment.
        message.add_attachment(content, maintype="application", subtype="octet-stream", filename=name)
    # Bytes.
    return message.as_bytes()


def deliver(seed: dict, samples: Path) -> int:
    """Purpose:  Drop the demo emails in the local mailbox and read them with the real intake.
    Inputs:   seed - the seed dict; samples - the sample folder.
    Output:   number of new emails read.
    Errors:   ValidationFailed from demo_email; UpstreamFailed from the intake.
    Security: none.
    Scope:    tooling; SOW steps 1-5 intake
    """
    # Local drop-folder client.
    client = mail_client()
    # One .eml per row.
    for index, row in enumerate(seed["emails"]):
        # Write it.
        (client.inbox / f"demo-{index}.eml").write_bytes(demo_email(row, index, samples))
    # Read and process inline.
    return MailIntake(client, file_store(), process_email).poll()
