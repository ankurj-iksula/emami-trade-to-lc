"""Module: lc / Step 5 part of the trade screen.
Builds TradeDetail.packs in the frontend Pack shape, one per LC draft of the trade (cancelled ones
are kept and shown). Each pack also carries its SWIFT fields ("swift") and the reasons it cannot
be submitted yet ("problems"), which the contract's Pack shape does not name.
Scope: BRD S5-A07, S5-A08, S5-A09, S5-W16; default Q13
"""

from django.utils import timezone

from apps.core.names import display_name
from apps.core.roles import Area, can_view
from apps.core.values import ident, iso_day
from apps.lc import checks, fields
from apps.lc.blocks import blocks_of
from apps.lc.declarations import declarations_view
from apps.lc.files import docs_view
from apps.lc.models import LCApplication
from apps.lc.packs import Status, base_of, is_cancelled, needs_check, pack_state
from apps.lc.words import amount_in_words

# States in which the documents can still change or go out.
WORKING = frozenset({Status.DRAFT, Status.SUBMITTED, Status.APPROVED})


def stamp(moment) -> str | None:
    """Purpose:  A date and time for the screen.
    Inputs:   moment - a datetime or None.
    Output:   ISO text to the minute, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Empty stays empty.
    return moment.isoformat(timespec="minutes") if moment else None


def local_stamp(moment) -> str | None:
    """Purpose:  A date and time for the screen, in India time.
    Inputs:   moment - a datetime or None.
    Output:   ISO text to the minute in the local time zone, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Empty stays empty.
    return timezone.localtime(moment).isoformat(timespec="minutes") if moment else None


def number(value) -> float | None:
    """Purpose:  A stored number for the screen.
    Inputs:   value - a Decimal or None.
    Output:   the number, or None when unknown.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Unknown stays unknown.
    return float(value) if value is not None else None


def tranche_part(app: LCApplication) -> dict:
    """Purpose:  The pack's identity, state and locked tranche values.
    Inputs:   app - the LC application.
    Output:   part of the Pack dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A03, S5-F03, S5-F09, S5-F20, S5-F21
    """
    # Screen shape.
    return {
        "id": str(app.pk),
        "line": ident(app.line_id),
        "cancelled": is_cancelled(app),
        "bank": str(app.bank_id),
        "vessel": app.vessel_name or None,
        "state": pack_state(app),
        "qty": number(app.quantity_mt),
        "amount": number(app.amount),
        "amountWords": amount_in_words(app.amount, app.currency) if app.amount else "",
        "fundingCode": app.funding_code or None,
        "confPct": number(app.confirmation_pct),
        "tenorDays": app.tenor_days,
        "lcNo": app.lc_number or None,
        "issuedOn": iso_day(app.issued_on),
        "givenOn": iso_day(getattr(app.line, "given_on", None)),
        "givenBy": display_name(getattr(app.line, "given_by", None)),
    }


def people_part(app: LCApplication) -> dict:
    """Purpose:  Who prepared, submitted, decided and sent the pack, and why it was returned or cancelled.
    Inputs:   app - the LC application with its users.
    Output:   part of the Pack dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W17, S5-A09; default Q10
    """
    # Screen shape.
    return {
        "generatedAt": stamp(app.generated_at),
        "preparedBy": display_name(app.generated_by),
        "submittedBy": display_name(app.submitted_by),
        "submittedAt": stamp(app.submitted_at),
        "decidedBy": display_name(app.decided_by),
        "decidedAt": stamp(app.decided_at),
        "returnReason": app.return_reason or None,
        "cancelReason": app.cancel_reason or None,
        "sendFailure": app.send_failure or None,
        "sentAt": local_stamp(app.sent_at),
        "sentBy": display_name(app.sent_by),
    }


def content_part(app: LCApplication) -> dict:
    """Purpose:  The pack's edits, declarations, documents, SWIFT fields and open problems.
    Inputs:   app - the LC application.
    Output:   part of the Pack dict.
    Errors:   none.
    Security: no storage path is included; files are named by id.
    Scope:    BRD S5-A05, S5-A07, S5-A08, S5-A09
    """
    # Source values once.
    base = base_of(app)
    # Screen shape.
    return {
        "edits": dict(app.overrides),
        "declarations": declarations_view(app),
        "docs": docs_view(app),
        "swift": fields.field_view(app, base),
        "problems": checks.submit_problems(app, base) if app.status == Status.DRAFT else [],
        "blocks": blocks_of(app) if app.status in WORKING else [],
        "needsCheck": needs_check(),
    }


def packs_section(trade, user) -> dict:
    """Purpose:  Section packs of the trade screen.
    Inputs:   trade - the trade; user - who looks at it.
    Output:   {"packs": [Pack]}; an empty list when no draft was made, and for users who may not view
              LCs. Funding code and confirmation cost are null for users who may not view financing.
    Errors:   none.
    Security: OWASP A01 - the rule of GET /lcs, and default Q-S6-A06-1.
    Scope:    SOW step 5; BRD S6-A06
    """
    # Same rule as the LC list.
    if not can_view(user, Area.LC):
        # Nothing to show.
        return {"packs": []}
    # Values only financing viewers see.
    hidden = {} if can_view(user, Area.FINANCING) else {"fundingCode": None, "confPct": None}
    # Every draft of the trade, cancelled ones included.
    apps = LCApplication.objects.filter(trade=trade).select_related(
        "bank",
        "trade",
        "line__given_by",
        "line__quote",
        "line__trade",
        "generated_by",
        "submitted_by",
        "decided_by",
        "sent_by",
    )
    # Screen shape.
    return {"packs": [tranche_part(app) | hidden | people_part(app) | content_part(app) for app in apps]}
