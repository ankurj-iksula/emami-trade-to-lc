"""Module: mailbox / manual upload.
A user uploads a document by hand (D12, D13): the file is checked, stored through the file store,
read, and handed to the step module that owns its kind. With no trade chosen, a sales contract starts
a contract-only trade through the Step 2 routing.
Scope: D12, D13; contract upload(file, kind, trade?) -> POST /api/uploads
"""

import inspect

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404, read_upload
from apps.core.audit import record_action
from apps.core.errors import ValidationFailed
from apps.core.roles import Area, require_change
from apps.extraction.routing import HANDLERS, link_email, trade_changed
from apps.extraction.service import ingest_upload
from apps.mailbox.kept import KEPT_KINDS, READ_AS, keep_upload
from apps.mailbox.mails import area_of, upload_mail
from apps.mailbox.models import DocumentKind
from apps.trades.models import Trade
from apps.trades.steps import STEP_AREA

# Kinds stored also when the file cannot be read, such as Excel; the user types the values (Q-S3-A02-2).
STORED_KINDS = ("q88", "vessel_nomination", "cost_statement", "lc_plan")
# HTTP status of a stored upload.
CREATED = 201


def accepts_trade(handler) -> bool:
    """Purpose:  Say whether a step module's handler can take a trade chosen by a user.
    Inputs:   handler - the routing handler of a document kind.
    Output:   True when it has a "trade" parameter.
    Errors:   none.
    Security: none.
    Scope:    D12, D13
    """
    # Parameter names of the handler.
    return "trade" in inspect.signature(handler).parameters


def trade_of(result) -> Trade | None:
    """Purpose:  The trade a step module's handler made or used.
    Inputs:   result - what the handler returned (a trade, a step record with a trade, or None).
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    D12, D13
    """
    # A trade itself.
    if isinstance(result, Trade):
        # As is.
        return result
    # A step record names its trade.
    return getattr(result, "trade", None)


def route_to(reading, trade: Trade | None) -> Trade | None:
    """Purpose:  Hand a new reading to its step module, with the trade a user chose if any.
    Inputs:   reading - the saved Extraction; trade - chosen trade or None.
    Output:   the trade the document now belongs to, or None.
    Errors:   ValidationFailed when a trade was chosen for a kind its module links by itself.
    Security: block rather than guess: a chosen trade is never silently dropped.
    Scope:    D12, D13
    """
    # Owner of the kind.
    handler = HANDLERS.get(reading.kind)
    # No owner: it waits in the review list.
    if handler is None:
        # Chosen trade, if any, stays the link.
        return trade
    # No trade chosen: the module links it.
    if trade is None:
        # Module decides.
        return trade_of(handler(reading))
    # A chosen trade needs a module that takes one.
    if not accepts_trade(handler):
        # Plain message.
        raise ValidationFailed(
            code="UPLOAD_TRADE",
            message="This kind of document is linked by the system. Upload it without a trade.",
        )
    # Module with the chosen trade; a revision keeps the chosen trade.
    return trade_of(handler(reading, trade=trade)) or trade


def chosen_trade(value) -> Trade | None:
    """Purpose:  Read the optional trade id of an upload.
    Inputs:   value - the "trade" form value.
    Output:   the trade, or None when no trade was chosen.
    Errors:   ValidationFailed for an id that is not a number; NotFound for an unknown trade.
    Security: OWASP A03 - digits only.
    Scope:    D12, D13
    """
    # No trade chosen.
    if value in (None, ""):
        # None.
        return None
    # Ids are numbers.
    if not str(value).isdigit():
        # Plain message.
        raise ValidationFailed(code="UPLOAD_TRADE", message="Choose a trade from the list.")
    # Trade or 404.
    return get_or_404(Trade.objects.all(), int(value))


def upload_area(kind: str) -> Area:
    """Purpose:  The area whose change right an upload of this kind needs.
    Inputs:   kind - the kind a user chose.
    Output:   the area.
    Errors:   ValidationFailed for an unknown kind.
    Security: OWASP A01 - an LC plan changes LC dates, so only finance uploads one.
    Scope:    SOW step 2; decision D31
    """
    # The plan of finance.
    if kind == DocumentKind.LC_PLAN:
        # Their right.
        return Area.GO_AHEAD
    # Right of the step the kind belongs to.
    area = STEP_AREA.get(KEPT_KINDS.get(kind)) or area_of(READ_AS.get(kind, kind))
    # Unknown.
    if area is None:
        # Plain message.
        raise ValidationFailed(code="UPLOAD_KIND", message="Choose what kind of document this is.")
    # Known.
    return area


def read_and_route(file: dict, kind: str, trade: Trade | None, user) -> dict:
    """Purpose:  Store and read an uploaded document, then hand it to the step that owns its kind.
    Inputs:   file - checked upload parts; kind - a read kind; trade - chosen trade or None; user - who.
    Output:   the Mail row of the upload.
    Errors:   ValidationFailed, NotFound or UpstreamFailed from routing and reading.
    Security: OWASP A09 audited, in one transaction with the store and the routing.
    Scope:    D12, D13
    """
    # Store, read, route and audit together.
    with transaction.atomic():
        # Imported here to keep the jobs module out of URL loading.
        from apps.extraction.jobs import extraction_service  # noqa: PLC0415 - avoids import cycle at start-up

        # Stored and read.
        reading = ingest_upload(extraction_service(), file, READ_AS.get(kind, kind), user)
        # Routed.
        linked = route_to(reading, trade)
        # The file belongs to that trade.
        link_email(reading, linked)
        # Later steps follow.
        trade_changed(linked, user)
        # Audit on the trade when there is one, else on the file.
        record_action(
            user, "DOCUMENT_UPLOADED", linked or reading.attachment, f"Uploaded {file['name'][:200]}"
        )
    # Mail row.
    return upload_mail(reading.attachment, (reading.kind, getattr(linked, "pk", None)))


@api_view(["POST"])
def upload(request: Request) -> Response:
    """Purpose:  Store one document uploaded by hand: read and routed, or kept for its trade.
    Inputs:   request - multipart {file, kind, trade?}.
    Output:   201 with the Mail row of the upload.
    Errors:   ValidationFailed (kind, trade, missing, too large or unreadable file), AccessDenied,
              NotFound, UpstreamFailed when reading or storage fails.
    Security: OWASP A01 change right of the kind's step; A04 type and size checked before storing,
              path built from a hash (the file name is never a path); A09 audited.
    Scope:    D12, D13; S3-W03 (Q88 by hand); S4-D04 (cost statement); S5-D08 (policy copy)
    """
    # Kind as sent.
    kind = str(request.data.get("kind", ""))
    # Change right of the kind's step.
    require_change(request.user, upload_area(kind))
    # Trade and file, both checked.
    trade, file = chosen_trade(request.data.get("trade")), read_upload(request, kind in STORED_KINDS)
    # Kept as it is, or read and routed.
    mail = (
        keep_upload(file, kind, trade, request.user)
        if kind in KEPT_KINDS
        else read_and_route(file, kind, trade, request.user)
    )
    # Mail row.
    return Response(mail, status=CREATED)
