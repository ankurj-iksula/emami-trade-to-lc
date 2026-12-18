"""Module: mailbox / stored file viewer and file kind registry.
GET /api/files/{id} serves every stored or generated file. The id is a prefix and a number, for
example "att-12". Each module registers a resolver for its prefix at start-up:
register_file_kind(prefix, resolver), resolver(pk, user) -> (file name, content type, bytes), and the
resolver raises NotFound or AccessDenied. This module owns "att" (attachments and uploads) and "eml"
(an email body with no file). PDF and images open inline; every other type downloads.
Scope: SOW steps 1-5 (document viewer); contract fileUrl -> GET /api/files/{id}
"""

import re
from collections.abc import Callable

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework.decorators import api_view
from rest_framework.request import Request

from apps.core.errors import AccessDenied, NotFound
from apps.core.providers import file_store
from apps.core.roles import Area, can_view
from apps.mailbox.links import kept_kind, reading_trades
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail
from apps.trades.api import trades_for

# File types the document viewer may show inline.
VIEWABLE_TYPES = frozenset({"application/pdf", "image/png", "image/jpeg"})
# File id form: a short lower-case prefix, a dash and a number.
FILE_ID = re.compile(r"^([a-z]{2,5})-(\d{1,12})$")
# Prefix to resolver; filled at start-up.
FILE_KINDS: dict[str, Callable] = {}


def register_file_kind(prefix: str, resolver: Callable) -> None:
    """Purpose:  Let a module serve its own stored files under one id prefix.
    Inputs:   prefix - for example "lcd"; resolver - function(pk, user) -> (name, type, bytes).
    Output:   none.
    Errors:   ValueError when two modules claim the same prefix.
    Security: the resolver does its own access check and raises NotFound or AccessDenied.
    Scope:    contract fileUrl
    """
    # One owner per prefix.
    if FILE_KINDS.get(prefix, resolver) is not resolver:
        # A programming error, caught at start-up.
        raise ValueError(f"File kind {prefix} already has a resolver.")
    # Remember the owner.
    FILE_KINDS[prefix] = resolver


def missing() -> NotFound:
    """Purpose:  The one not-found error of the file viewer.
    Inputs:   none.
    Output:   a NotFound error to raise.
    Errors:   none.
    Security: OWASP A01 - the same answer for a missing file, a bad id and an unknown prefix.
    Scope:    contract fileUrl
    """
    # Typed error.
    return NotFound(code="NOT_FOUND", message="The record was not found.")


def require_trade_view(user, trade_id) -> None:
    """Purpose:  Check that the user may view a file's trade, or the mailbox when it has none.
    Inputs:   user - the request user; trade_id - the file's trade id, or None.
    Output:   none.
    Errors:   AccessDenied; NotFound when the trade is not visible.
    Security: OWASP A01 - the same rule as GET /trades/{id}; files with no trade need mailbox view.
    Scope:    contract fileUrl
    """
    # No trade: mailbox view.
    if trade_id is None:
        # Mailbox rule.
        if not can_view(user, Area.TRADE_CONFIRMATION):
            # Refuse.
            raise AccessDenied(code="FILE_VIEW_DENIED", message="You do not have access to view this.")
        # Allowed.
        return
    # The trade must be visible to the user.
    if not trades_for(user).filter(pk=trade_id).exists():
        # Same answer as a missing file.
        raise missing()


def require_owner_view(user, trade_id, kind: str) -> None:
    """Purpose:  Check that a user may open a file or an email.
    Inputs:   user - who asks; trade_id - its trade, or None; kind - its document kind.
    Output:   none.
    Errors:   NotFound, AccessDenied.
    Security: OWASP A01 - the rule of the trade and the rule of the kind must both hold; an LC plan has no
              trade, so only its own rule counts.
    Scope:    SOW steps 1-5; decision D31
    """
    # An LC plan is read by people who do not see the mailbox.
    if trade_id is not None or kind != DocumentKind.LC_PLAN:
        # Access to the trade, or to the mailbox.
        require_trade_view(user, trade_id)
    # Quotes and plans have their own view right.
    require_kind_view(user, kind)


def reading_kind(field: str, owner_id: int | None) -> str:
    """Purpose:  The document kind of the newest reading of an email or a file.
    Inputs:   field - "email_id" or "attachment_id"; owner_id - its id, or None.
    Output:   the kind, or "" when it has no reading.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A06-1
    """
    # No owner, no kind.
    if owner_id is None:
        # Empty.
        return ""
    # Kind of the newest reading.
    return reading_trades(field, [owner_id]).get(owner_id, ("", None))[0]


def require_kind_view(user, kind: str) -> None:
    """Purpose:  Refuse a funding quote or an LC plan to a user without its view right.
    Inputs:   user - who asks; kind - the document kind of the file.
    Output:   none.
    Errors:   NotFound (same answer as a missing file) for a quote and a user without that right.
    Security: OWASP A01 - quotes hold funding codes and costs (default Q-S6-A06-1).
    Scope:    default Q-S6-A06-1
    """
    # Quotes need the financing view, the plan needs its own.
    area = {DocumentKind.BANK_QUOTE: Area.FINANCING, DocumentKind.LC_PLAN: Area.LC_PLAN}.get(kind)
    # Not allowed.
    if area and not can_view(user, area):
        # Same answer as a missing file.
        raise missing()


def file_kind(item: Attachment) -> str:
    """Purpose:  The document kind of a stored file.
    Inputs:   item - the Attachment.
    Output:   the kind of its email, else of its own reading, else of the kept file; or "".
    Errors:   none.
    Security: one answer used by every check on who may open a file (OWASP A01).
    Scope:    defaults Q-S6-A06-1, Q-S4-D04-1
    """
    # Its email first.
    read = email_kind(item.email) or reading_kind("attachment_id", item.pk)
    # Else what it was kept as.
    return read or kept_kind(item)


def email_kind(email: InboundEmail | None) -> str:
    """Purpose:  The document kind of an email.
    Inputs:   email - the email, or None for a file without one.
    Output:   the kind it was classified as, or set by a user; else the kind of its reading; or "".
    Errors:   none.
    Security: OWASP A01 - a bank quote whose values could not be read is still a bank quote.
    Scope:    default Q-S6-A06-1
    """
    # No email.
    if email is None:
        # No kind.
        return ""
    # The email's own kind first.
    return email.kind or reading_kind("email_id", email.pk)


def attachment_trade(item: Attachment) -> int | None:
    """Purpose:  The trade a stored file belongs to.
    Inputs:   item - the Attachment.
    Output:   the trade id: the kept file's trade, else its email's trade, else its reading's trade.
    Errors:   none.
    Security: one answer used by every access check on a file (OWASP A01).
    Scope:    BRD S1-W05, S5-D08
    """
    # Kept for a trade, or linked through its email.
    direct = item.trade_id or getattr(item.email, "trade_id", None)
    # Else the trade of its reading.
    return direct or reading_trades("attachment_id", [item.pk]).get(item.pk, ("", None))[1]


def attachment_resolver(pk: int, user) -> tuple[str, str, bytes]:
    """Purpose:  Resolve "att-<pk>": an email attachment or a hand upload.
    Inputs:   pk - attachment id; user - the request user.
    Output:   (file name, content type, bytes).
    Errors:   NotFound, AccessDenied.
    Security: OWASP A01 trade view check; the storage path never leaves the server.
    Scope:    SOW steps 1-5
    """
    # The file row with its email.
    item = Attachment.objects.select_related("email").filter(pk=pk).first()
    # Missing.
    if item is None:
        # Not found.
        raise missing()
    # Access to its trade and its kind.
    require_owner_view(user, attachment_trade(item), file_kind(item))
    # File parts.
    return item.filename, item.content_type, file_store().read(item.blob_path)


def email_resolver(pk: int, user) -> tuple[str, str, bytes]:
    """Purpose:  Resolve "eml-<pk>": the body text of an email, for an email with no file.
    Inputs:   pk - email id; user - the request user.
    Output:   (file name, "text/plain; charset=utf-8", bytes).
    Errors:   NotFound, AccessDenied.
    Security: OWASP A01 trade view check; served as plain text, never as HTML.
    Scope:    SOW steps 1-5 (document viewer for body-only emails)
    """
    # The email.
    email = InboundEmail.objects.filter(pk=pk).first()
    # Missing.
    if email is None:
        # Not found.
        raise missing()
    # Access to its trade and its kind.
    require_owner_view(user, email.trade_id, email_kind(email))
    # Body as a text file.
    return f"email-{pk}.txt", "text/plain; charset=utf-8", email.body_text.encode("utf-8")


@api_view(["GET"])
def stored_file(request: Request, file_id: str) -> HttpResponse:
    """Purpose:  Send one stored or generated file to the viewer or as a download.
    Inputs:   request - GET; file_id - "<prefix>-<number>".
    Output:   the file bytes; PDF and images inline, other types as an attachment.
    Errors:   NotFound for a bad id or unknown prefix; whatever the resolver raises.
    Security: OWASP A01 resolver access checks; A03 non-viewer types never open inline and nosniff
              stops type guessing; the file name is encoded safely.
    Scope:    contract fileUrl -> GET /api/files/{id}
    """
    # Prefix and number.
    match = FILE_ID.match(file_id)
    # Resolver of the prefix.
    resolver = FILE_KINDS.get(match.group(1)) if match else None
    # Bad id or unknown prefix.
    if resolver is None:
        # Not found.
        raise missing()
    # File parts.
    name, content_type, content = resolver(int(match.group(2)), request.user)
    # Viewer types open inline; the rest download with a neutral type.
    inline = content_type in VIEWABLE_TYPES
    # Response with a safe type.
    response = HttpResponse(content, content_type=content_type if inline else "application/octet-stream")
    # Safely encoded name.
    response["Content-Disposition"] = content_disposition_header(not inline, name)
    # No type guessing.
    response["X-Content-Type-Options"] = "nosniff"
    # File response.
    return response
