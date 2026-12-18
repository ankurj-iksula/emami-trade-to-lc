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
from apps.vessels import port_choice
from apps.vessels.checklist import check_view, checks_of, email_imo, insurance_view, values_of
from apps.vessels.models import VesselNomination
from apps.vessels.records import day_of, in_play, when_text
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
    Output:   {"vessel", "eta"}; both None while nothing is nominated. With several vessels, every name
              and the first arrival.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F08 (latest ETA on the trade)
    """
    # Vessels in play, in the order they were nominated.
    vessels = in_play(trade)[::-1]
    # Their names, leaving out empty ones.
    names = " and ".join(filter(None, (item.vessel_name for item in vessels)))
    # First arrival day, if known.
    first = day_of(min(filter(None, (item.eta for item in vessels)), default=None))
    # Card fields.
    return {"vessel": names or None, "eta": first and first.isoformat()}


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
    # Engine shape, where only a person's check counts as checked.
    rows = [
        review.field_view(field, high) | {"checked": review.checked_by_person(field)}
        for field in nomination.extraction.fields.all()
    ]
    # The choice from the port master joins them.
    return port_choice.with_choice(nomination, rows)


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
            "portName": getattr(nomination.port, "name", None),
            "portCode": getattr(nomination.port, "code", None),
            "contractRef": nomination.reference or None,
            "linkState": "confirmed" if nomination.link_confirmed else "auto",
            "fields": fields_view(nomination),
            "insurance": insurance_view(values_of(nomination)),
            "status": STATUS_VIEW[nomination.status],
        }
        | decision_view(nomination)
    )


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
    Output:   {"nominations", "checks", "accepted", "vesselEmails", "voyageClosed", "vessels"}; the
              first ones are of the newest vessel in play, "vessels" has them for each vessel in play.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W04, S3-A03, S3-A04, S3-A07; defaults Q-S3-A05-1, Q-S4-A02-1
    """
    # Vessels in play, newest first.
    vessels = in_play(trade)
    # Every nomination of the trade, newest first.
    nominations = trade.nominations.select_related("extraction__email", "decided_by", "port").order_by("-pk")
    # What each vessel in play shows.
    shown = [{"nomination": str(item.pk)} | review_view(item) for item in vessels]
    # The newest one alone, as a trade with one vessel reads it; empty without a vessel.
    newest = dict(shown[0]) if shown else {"nomination": None} | review_view(None)
    # Not a key of the trade itself.
    newest.pop("nomination")
    # Screen shapes.
    return {"nominations": list(map(nomination_view, nominations)), "vessels": shown} | newest


def review_view(nomination: VesselNomination | None) -> dict:
    """Purpose:  The checklist, accepted lines, timeline and voyage of one vessel.
    Inputs:   nomination - a vessel in play, or None when the trade has none.
    Output:   {"checks", "accepted", "vesselEmails", "voyageClosed"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W04, S3-A03, S3-A07; default Q-S4-A02-1
    """
    # Screen shapes.
    return {
        "checks": [check_view(line) for line in checks_of(nomination)],
        "accepted": dict(nomination.acks) if nomination else {},
        "vesselEmails": timeline_of(nomination),
        "voyageClosed": bool(nomination and nomination.voyage_closed_at),
    }
