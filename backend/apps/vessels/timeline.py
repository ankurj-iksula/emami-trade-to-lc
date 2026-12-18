"""Module: vessels / follow-up emails and the vessel timeline.
Links ETA, ETD, loading, discharge and port change emails to the live nomination of the same vessel
name, keeps each as a timeline event and keeps the latest ETA current. An email links on its own
only when exactly one open trade has that vessel; otherwise it stays in the unlinked list.
Scope: SOW step 3; BRD S3-W08, S3-W09, S3-F07, S3-F08, S3-A06, S3-A07;
defaults Q-S3-F01-1, Q-S3-F01-2, Q-S3-A06-1, Q-S3-A06-2
"""

import re
from datetime import UTC, datetime

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.extraction.routing import link_email
from apps.trades.models import Trade
from apps.trades.values import first_number
from apps.vessels.models import VesselEvent, VesselNomination
from apps.vessels.records import (
    LIVE,
    as_datetime,
    current_nomination,
    is_named,
    plain_name,
    when_text,
)

# Words in the update type (or subject) and the event they mean; first hit wins.
KIND_WORDS = (
    (
        re.compile(r"port change|change of (?:discharge )?port|(?:new|revised) (?:discharge )?port", re.I),
        VesselEvent.Kind.PORT_CHANGE,
    ),
    (re.compile(r"discharg", re.I), VesselEvent.Kind.DISCHARGE),
    (re.compile(r"\bload(?:ing|ed)\b", re.I), VesselEvent.Kind.LOADING),
    (re.compile(r"\betd\b|depart|sailed", re.I), VesselEvent.Kind.ETD),
    (re.compile(r"\beta\b|arriv", re.I), VesselEvent.Kind.ETA),
)
# Screen name of each stored kind.
KIND_VIEW = {VesselEvent.Kind.PORT_CHANGE: "portChange"}
# Most live nominations compared by name.
LIVE_LIMIT = 500


def event_kind(text: str) -> str:
    """Purpose:  Turn the update type text into an event kind.
    Inputs:   text - for example "ETA update" or "Discharge commenced".
    Output:   the VesselEvent kind; "other" when no word matches.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W08
    """
    # First matching pattern.
    return next((kind for pattern, kind in KIND_WORDS if pattern.search(text or "")), VesselEvent.Kind.OTHER)


def open_voyages(vessel_name: str) -> list[VesselNomination]:
    """Purpose:  Every live nomination with an open voyage that carries a vessel name.
    Inputs:   vessel_name - the name as written in the email.
    Output:   the nominations, newest first.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-F01-1 (closed voyages are never candidates), Q-S3-F01-2
    """
    # Normalised name; empty names never match.
    wanted = plain_name(vessel_name)
    # Live, linked, voyage still open, newest first.
    live = VesselNomination.objects.filter(
        status__in=LIVE, trade__isnull=False, voyage_closed_at__isnull=True
    ).order_by("-pk")[:LIVE_LIMIT]
    # Same name.
    return [item for item in live if is_named(item, wanted)]


def candidates_for(extraction: Extraction) -> list[int]:
    """Purpose:  The trades a user can pick from for a follow-up email that is not linked.
    Inputs:   extraction - the update reading.
    Output:   trade ids, newest nomination first, each once.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-1 (the candidate trades are shown)
    """
    # Trades of the matching voyages.
    trades = [item.trade_id for item in open_voyages(review.values_of(extraction).get("vessel_name", ""))]
    # Each once, in order.
    return list(dict.fromkeys(trades))


def target_of(vessel_name: str) -> VesselNomination | None:
    """Purpose:  The live nomination a follow-up email belongs to, by vessel name.
    Inputs:   vessel_name - the name as written in the email.
    Output:   the nomination when exactly one open trade has that vessel; otherwise None.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-F01-1, Q-S3-F01-2
    """
    # Matching voyages.
    matches = open_voyages(vessel_name)
    # Exactly one trade, or a person links it.
    return matches[0] if len({item.trade_id for item in matches}) == 1 else None


def describe(kind: str, when: datetime, values: dict[str, str]) -> str:
    """Purpose:  The plain sentence a timeline event shows.
    Inputs:   kind - the event kind; when - the date the email gives; values - the values read.
    Output:   for example "ETA update: 2025-09-25, port Kandla".
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A07
    """
    # Quantity and port, when written.
    parts = [f"{values[key]}" for key in ("quantity_mt", "port") if values.get(key)]
    # Kind, date and the rest.
    return ", ".join([f"{VesselEvent.Kind(kind).label}: {timezone.localdate(when).isoformat()}", *parts])[
        :300
    ]


def add_event(nomination: VesselNomination, extraction: Extraction) -> VesselEvent:
    """Purpose:  Keep a follow-up email as an event of a nomination and update its latest dates.
    Inputs:   nomination - the linked nomination; extraction - the update reading.
    Output:   the new event.
    Errors:   none.
    Security: OWASP A09 - the system action is audited on the trade.
    Scope:    BRD S3-F07, S3-F08, S3-A06
    """
    # Values as read.
    values = review.values_of(extraction)
    # Kind from the update type, else the subject.
    kind = event_kind(values.get("event_kind") or getattr(extraction.email, "subject", ""))
    # Date the email gives, else when it arrived.
    when = as_datetime(values.get("event_date", "")) or getattr(extraction.email, "received_at", None)
    # Event row.
    event = VesselEvent.objects.create(
        nomination=nomination,
        kind=kind,
        event_at=when or datetime.now(UTC),
        quantity_mt=first_number(values.get("quantity_mt", "")),
        port=values.get("port", "")[:200],
        source_email=extraction.email,
        extraction=extraction,
        note=describe(kind, when or datetime.now(UTC), values),
    )
    # Latest ETA, ETD and discharged total.
    apply_event(nomination, event)
    # Linked updates need no review.
    review.close(extraction, Extraction.Status.CONFIRMED, None)
    # Mailbox shows the trade.
    link_email(extraction, nomination.trade)
    # History of the trade.
    record_action(None, f"VESSEL_{kind.upper()}", nomination, event.note)
    # The event.
    return event


def apply_event(nomination: VesselNomination, event: VesselEvent) -> None:
    """Purpose:  Keep the nomination's latest ETA, ETD and discharged total current.
    Inputs:   nomination - the nomination; event - the new event.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F07, S3-F08 (latest ETA shown on the trade)
    """
    # Latest arrival estimate.
    nomination.eta = event.event_at if event.kind == VesselEvent.Kind.ETA else nomination.eta
    # Latest departure estimate.
    nomination.etd = event.event_at if event.kind == VesselEvent.Kind.ETD else nomination.etd
    # Running discharged total.
    nomination.discharged_mt += (event.quantity_mt or 0) if event.kind == VesselEvent.Kind.DISCHARGE else 0
    # Save the three values.
    nomination.save(update_fields=["eta", "etd", "discharged_mt", "updated_at"])


def voyage_of(trade: Trade) -> VesselNomination:
    """Purpose:  The vessel of the trade a user chose for a follow-up email.
    Inputs:   trade - the chosen trade.
    Output:   its nomination in play.
    Errors:   InvalidTransition when the trade has no vessel or its voyage is closed.
    Security: OWASP A04 - a closed voyage takes no more updates.
    Scope:    defaults Q-S3-A06-1, Q-S3-F01-1
    """
    # Nomination in play.
    nomination = current_nomination(trade)
    # No vessel yet.
    if nomination is None:
        # Plain sentence.
        refuse("This trade has no vessel yet. Link the vessel nomination first.", code="NO_VESSEL")
    # Closed by a user.
    if nomination.voyage_closed_at:
        # Plain sentence.
        refuse("The voyage of this trade is closed, so it takes no more updates.", code="VOYAGE_CLOSED")
    # The vessel.
    return nomination


def detach(extraction: Extraction, _user) -> None:
    """Purpose:  Take a follow-up email off a vessel timeline before a user links it elsewhere.
    Inputs:   extraction - the update reading; _user - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the removal is in the trade's history.
    Scope:    default Q-S3-A06-1 (ETA, ETD and discharged total follow the events that stay)
    """
    # Events made from this reading.
    for event in extraction.vessel_events.select_related("nomination"):
        # Their vessel.
        nomination = event.nomination
        # History line.
        record_action(None, "VESSEL_EVENT_UNLINKED", nomination, event.note)
        # Off the timeline.
        event.delete()
        # Dates and total without it.
        recount(nomination)


def recount(nomination: VesselNomination) -> None:
    """Purpose:  Work out the latest ETA, ETD and the discharged total from the events that are left.
    Inputs:   nomination - the nomination.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F07, S3-F08
    """
    # ETA of the nomination itself, before any follow-up.
    read = review.values_of(nomination.extraction) if nomination.extraction else {}
    # Back to the start.
    nomination.eta, nomination.etd, nomination.discharged_mt = as_datetime(read.get("eta", "")), None, 0
    # Saved here so it also counts when no event is left.
    nomination.save(update_fields=["eta", "etd", "discharged_mt", "updated_at"])
    # Every event again, in arrival order.
    for event in nomination.events.all():
        # Same rules as on arrival.
        apply_event(nomination, event)


def on_vessel_update(extraction: Extraction, trade: Trade | None = None) -> VesselEvent | None:
    """Purpose:  Link a follow-up email to its nomination, or leave it unlinked for a user.
    Inputs:   extraction - the update reading; trade - the trade a user chose, or None.
    Output:   the new event, or None when the email stays unlinked.
    Errors:   see voyage_of.
    Security: none.
    Scope:    BRD S3-W09, S3-A06; defaults Q-S3-A06-1 (unlinked list; nothing deleted), Q-S3-F01-1
    """
    # The chosen trade's vessel, else the one with that name.
    nomination = voyage_of(trade) if trade else target_of(review.values_of(extraction).get("vessel_name", ""))
    # No single match: the email and its reading stay for a user to link.
    if nomination is None:
        # Nothing linked.
        return None
    # Linked.
    return add_event(nomination, extraction)


def timeline_of(nomination: VesselNomination | None) -> list[dict]:
    """Purpose:  The vessel timeline of a trade's current nomination, oldest first.
    Inputs:   nomination - the current nomination, or None.
    Output:   list of VesselEvent dicts; events of earlier nominations of the same vessel included.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A07
    """
    # Nothing nominated.
    if nomination is None:
        # Empty timeline.
        return []
    # Events of the trade's nominations, with their emails.
    events = VesselEvent.objects.filter(nomination__trade_id=nomination.trade_id).select_related(
        "source_email", "nomination"
    )
    # Same vessel only.
    wanted = plain_name(nomination.vessel_name)
    # Screen shapes.
    return [
        event_view(event)
        for event in events
        if event.nomination_id == nomination.pk or is_named(event.nomination, wanted)
    ]


def event_view(event: VesselEvent) -> dict:
    """Purpose:  One timeline event in the VesselEvent shape.
    Inputs:   event - the event with its email.
    Output:   the VesselEvent dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A07; default Q-S3-A06-2 (a port change waits for a user)
    """
    # Screen shape; the email parts first.
    return email_parts(event) | {
        "id": str(event.pk),
        "what": event.note,
        "kind": KIND_VIEW.get(event.kind, event.kind),
        "qtyMt": float(event.quantity_mt) if event.quantity_mt is not None else None,
        "port": event.port or None,
        "accepted": event.accepted_at is not None,
    }


def email_parts(event: VesselEvent) -> dict:
    """Purpose:  When, from whom and from which mail a timeline event came.
    Inputs:   event - the event with its email.
    Output:   {"t", "from", "mailId"}; the event date and no sender when there is no email.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A07
    """
    # The email, if any.
    email = event.source_email
    # No email: the event date only.
    if email is None:
        # Parts.
        return {"t": when_text(event.event_at), "from": "", "mailId": None}
    # Parts from the email.
    return {"t": when_text(email.received_at), "from": email.sender, "mailId": f"in-{email.pk}"}
