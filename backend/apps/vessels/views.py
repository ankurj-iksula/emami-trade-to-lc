"""Module: vessels / Step 3 parts of the trade screens.
The vessel and ETA on every trade card, and the Step 3 sections of the trade detail: the
nominations with their reviewed fields, the checklist, the accepted lines with their reasons, the
vessel timeline and whether the voyage is closed. Shapes follow frontend/src/api/types.ts; a value
the build has no source for is null.
Scope: SOW step 3; BRD S3-W04, S3-A03, S3-A07
"""

from apps.core.names import display_name
from apps.extraction import review
from apps.trades.models import Trade
from apps.vessels.checklist import check_view, checks_of, insurance_view, values_of
from apps.vessels.models import VesselNomination
from apps.vessels.records import current_nomination, day_of, when_text
from apps.vessels.timeline import timeline_of

# Screen name of each stored status.
STATUS_VIEW = {
    VesselNomination.Status.PENDING: "pending",
    VesselNomination.Status.APPROVED: "approved",
    VesselNomination.Status.REJECTED: "notAccepted",
    VesselNomination.Status.REPLACED: "substituted",
}


def card(trade: Trade) -> dict:
    """Purpose:  The vessel name and latest ETA on the trade card.
    Inputs:   trade - the trade.
    Output:   {"vessel", "eta"}; both None while nothing is nominated.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F08 (latest ETA on the trade)
    """
    # Nomination in play.
    nomination = current_nomination(trade)
    # ETA day, if known.
    eta = day_of(nomination.eta) if nomination else None
    # Card fields.
    return {"vessel": nomination.vessel_name or None if nomination else None, "eta": eta and eta.isoformat()}


def fields_view(nomination: VesselNomination) -> list[dict]:
    """Purpose:  The reviewed vessel fields of a nomination in the TcField shape.
    Inputs:   nomination - the nomination.
    Output:   list of TcField dicts in screen order; empty without a reading.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-1 (the user confirms or edits every field)
    """
    # Nothing read.
    if nomination.extraction is None:
        # No fields.
        return []
    # Threshold once.
    high = review.high_threshold()
    # Engine shape (includes "found" and "bodyValue").
    return [review.field_view(field, high) for field in nomination.extraction.fields.all()]


def nomination_view(nomination: VesselNomination) -> dict:
    """Purpose:  One nomination in the Nomination shape.
    Inputs:   nomination - the nomination.
    Output:   the Nomination dict.
    Errors:   none.
    Security: the file is named by its id only, never by its storage path.
    Scope:    BRD S3-D01, S3-F01..S3-F09; defaults Q-S3-F09-1, Q-S3-F03-1
    """
    # Shape, with the source documents and the decision added.
    return (
        source_view(nomination)
        | {
            "id": str(nomination.pk),
            "vesselName": nomination.vessel_name,
            "imo": nomination.imo_number or None,
            "emailImo": email_imo(nomination),
            "dischargePort": nomination.discharge_port or None,
            "contractRef": nomination.reference or None,
            "linkState": "confirmed" if nomination.link_confirmed else "auto",
            "fields": fields_view(nomination),
            "insurance": insurance_view(values_of(nomination)),
            "status": STATUS_VIEW[nomination.status],
        }
        | decision_view(nomination)
    )


def email_imo(nomination: VesselNomination) -> str | None:
    """Purpose:  The IMO number the nomination email gives when it differs from the Q88.
    Inputs:   nomination - the nomination.
    Output:   the email's IMO number, or None when they agree or only one gives it.
    Errors:   none.
    Security: none.
    Scope:    Q-S3-A04-1; default Q2 (the file value is used, the email value is shown)
    """
    # Nothing read.
    if nomination.extraction is None:
        # No value.
        return None
    # The IMO field, if read.
    field = nomination.extraction.fields.filter(key="imo_number").first()
    # Its body value, when it differs from the file.
    return (field.body_value or None) if field else None


def source_view(nomination: VesselNomination) -> dict:
    """Purpose:  When the nomination arrived and which file holds its Q88.
    Inputs:   nomination - the nomination.
    Output:   {"receivedAt", "q88Doc"}; q88Doc is None when the email had no file.
    Errors:   none.
    Security: the file is named by its id only, never by its storage path.
    Scope:    BRD S3-W03, S3-D01
    """
    # The reading and its email.
    extraction = nomination.extraction
    # The email, if any.
    email = getattr(extraction, "email", None)
    # File id of the first attachment.
    attachment = getattr(extraction, "attachment_id", None)
    # Parts.
    return {
        "receivedAt": when_text(email.received_at if email else nomination.created_at),
        "q88Doc": f"att-{attachment}" if attachment else None,
    }


def decision_view(nomination: VesselNomination) -> dict:
    """Purpose:  Who decided on the vessel, when and why; empty while nobody has.
    Inputs:   nomination - the nomination.
    Output:   {"decidedBy", "decidedAt", "reason"} or {}.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A05 (record who decided and when)
    """
    # Not decided yet.
    if nomination.decided_by is None:
        # Nothing to add.
        return {}
    # Decision fields.
    return {
        "decidedBy": display_name(nomination.decided_by),
        "decidedAt": when_text(nomination.decided_at),
        "reason": nomination.decision_reason or None,
    }


def section(trade: Trade, _user) -> dict:
    """Purpose:  The Step 3 sections of the trade detail.
    Inputs:   trade - the trade; _user - unused.
    Output:   {"nominations", "checks", "accepted", "vesselEmails", "voyageClosed"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W04, S3-A03, S3-A04, S3-A07; default Q-S3-A05-1
    """
    # Nomination in play.
    current = current_nomination(trade)
    # Every nomination of the trade, newest first.
    nominations = trade.nominations.select_related("extraction__email", "decided_by").order_by("-pk")
    # Screen shapes.
    return {
        "nominations": [nomination_view(item) for item in nominations],
        "checks": [check_view(line) for line in checks_of(current)],
        "accepted": dict(current.acks) if current else {},
        "vesselEmails": timeline_of(current),
        "voyageClosed": bool(current and current.voyage_closed_at),
    }
