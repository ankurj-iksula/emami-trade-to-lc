"""Module: lc / Step 5 part of the trade screen.
Builds TradeDetail.packs in the frontend Pack shape, one per LC draft of the trade (cancelled ones
are kept and shown). Each pack also carries its SWIFT fields ("swift") and the reasons it cannot
be submitted yet ("problems"), which the contract's Pack shape does not name.
Scope: BRD S5-A07, S5-A08, S5-A09, S5-W16; default Q13
"""

from django.utils import timezone

from apps.core.names import display_name
from apps.lc import checks, fields
from apps.lc.declarations import declarations_view
from apps.lc.files import docs_view
from apps.lc.models import LCApplication
from apps.lc.packs import Status, base_of
from apps.lc.words import amount_in_words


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
        "bank": str(app.bank_id),
        "state": app.status,
        "qty": float(app.quantity_mt),
        "amount": float(app.amount),
        "amountWords": amount_in_words(app.amount, app.currency),
        "fundingCode": app.funding_code or None,
        "confPct": number(app.confirmation_pct),
        "tenorDays": app.tenor_days,
        "lcNo": app.lc_number or None,
        "issuedOn": app.issued_on.isoformat() if app.issued_on else None,
    }


def people_part(app: LCApplication) -> dict:
    """Purpose:  Who prepared, submitted, decided and sent the pack, and why it was returned or held.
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
        "holdReason": app.hold_reason or None,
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
    }


def packs_section(trade, _user) -> dict:
    """Purpose:  Section packs of the trade screen.
    Inputs:   trade - the trade; _user - unused.
    Output:   {"packs": [Pack]}; an empty list when no draft was made.
    Errors:   none.
    Security: none beyond the caller's view check.
    Scope:    SOW step 5
    """
    # Every draft of the trade, cancelled ones included.
    apps = LCApplication.objects.filter(trade=trade).select_related(
        "bank", "trade", "allocation", "generated_by", "submitted_by", "decided_by", "sent_by"
    )
    # Screen shape.
    return {"packs": [tranche_part(app) | people_part(app) | content_part(app) for app in apps]}
