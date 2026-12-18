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
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.routing import link_email
from apps.trades.models import Trade
from apps.trades.values import first_number
from apps.vessels.forwarded import Original, is_forwarded, original_of
from apps.vessels.models import VesselEvent, VesselNomination
from apps.vessels.records import (
    LIVE,
    as_datetime,
    in_play,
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
# Checklist lines judged on the arrival date.
ETA_LINES = ("insurance", "age")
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


def live_voyages() -> list[VesselNomination]:
    """Purpose:  Every live nomination of a trade with an open voyage.
    Inputs:   none.
    Output:   the nominations, newest first.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-1 (closed voyages are never candidates)
    """
    # Live, linked, voyage still open.
    live = VesselNomination.objects.filter(
        status__in=LIVE, trade__isnull=False, voyage_closed_at__isnull=True
    )
    # Newest first.
    return list(live.order_by("-pk")[:LIVE_LIMIT])


def open_voyages(vessel_name: str, live: list[VesselNomination] | None = None) -> list[VesselNomination]:
    """Purpose:  Every live nomination with an open voyage that carries a vessel name.
    Inputs:   vessel_name - the name as written in the email; live - live_voyages(), when known already.
    Output:   the nominations, newest first.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-F01-1 (closed voyages are never candidates), Q-S3-F01-2
    """
    # Normalised name; empty names never match.
    wanted = plain_name(vessel_name)
    # Same name.
    return [item for item in (live_voyages() if live is None else live) if is_named(item, wanted)]


def candidates_of(readings: list[Extraction]) -> dict[int, list[int]]:
    """Purpose:  The trades a user can pick from for follow-up emails that are not linked.
    Inputs:   readings - the update readings.
    Output:   {reading id: trade ids, newest nomination first, each once}.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-1 (the candidate trades are shown)
    """
    # The vessel name of every reading, as checked by the user.
    fields = ExtractedField.objects.filter(extraction__in=readings, key="vessel_name")
    # By reading.
    names = {
        item.extraction_id: item.final_value for item in fields.exclude(review=ExtractedField.Review.REJECTED)
    }
    # Voyages, read once for all of them.
    live = live_voyages() if names else []
    # Trades of the matching voyages, each once, in order.
    return {
        item.pk: list(dict.fromkeys(v.trade_id for v in open_voyages(names.get(item.pk, ""), live)))
        for item in readings
    }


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
    # Date the email gives, else when it was sent or arrived.
    when = as_datetime(values.get("event_date", "")) or sent_at(extraction.email)
    # Event row.
    event = VesselEvent.objects.create(
        nomination=nomination,
        kind=kind,
        event_at=when,
        quantity_mt=first_number(values.get("quantity_mt", "")),
        port=values.get("port", "")[:200],
        source_email=extraction.email,
        extraction=extraction,
        note=describe(kind, when, values),
        **original_columns(forward_of(extraction.email)),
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


def forward_of(email) -> Original | None:
    """Purpose:  The original sender and date when an email is a forward.
    Inputs:   email - the stored email, or None for an uploaded file.
    Output:   the Original; None when it was not forwarded.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Not an email, or not a forward.
    if email is None or not is_forwarded(email.subject, email.body_text):
        # Sent as it is.
        return None
    # From the forwarded header.
    return original_of(email.body_text)


def sent_at(email) -> datetime:
    """Purpose:  When a follow-up email was sent: the original date of a forward, else its arrival.
    Inputs:   email - the stored email, or None for an uploaded file.
    Output:   the moment; now for an uploaded file.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1
    """
    # Original date of a forward, when readable.
    original = getattr(forward_of(email), "sent_at", None)
    # Else its arrival, else now.
    return original or getattr(email, "received_at", datetime.now(UTC))


def original_columns(original: Original | None) -> dict:
    """Purpose:  The event columns that keep a forward's original sender and date.
    Inputs:   original - the Original, or None when not forwarded.
    Output:   column to value; {} when not forwarded.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-M03-1 (the event is flagged when the date is not readable)
    """
    # Nothing to keep.
    if original is None:
        # No columns.
        return {}
    # Sender, date and the flag.
    return {
        "original_sender": original.sender,
        "original_at": original.sent_at,
        "date_unsure": original.sent_at is None,
    }


def forget_lines(nomination: VesselNomination, rules: tuple[str, ...]) -> None:
    """Purpose:  Withdraw the reasons of some checklist lines on a vessel that is not decided yet.
    Inputs:   nomination - the nomination, saved by the caller; rules - the line ids.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a reason given for an earlier value never covers the new one.
    Scope:    default Q-S3-A05-1 (the reasons of an approved vessel stay as given)
    """
    # A decided vessel keeps its reasons.
    if nomination.status != VesselNomination.Status.PENDING:
        # Done.
        return
    # Each line.
    for rule in rules:
        # Its reason, if any.
        nomination.acks.pop(rule, None)


def apply_event(nomination: VesselNomination, event: VesselEvent) -> None:
    """Purpose:  Keep the nomination's latest ETA, ETD and discharged total current.
    Inputs:   nomination - the nomination; event - the new event.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F07, S3-F08 (latest ETA shown on the trade)
    """
    # Arrival estimate.
    if event.kind == VesselEvent.Kind.ETA:
        # Latest one.
        nomination.eta = event.event_at
        # A reason given for the earlier arrival date does not cover the new one.
        forget_lines(nomination, ETA_LINES)
    # Departure estimate.
    elif event.kind == VesselEvent.Kind.ETD:
        # Latest one.
        nomination.etd = event.event_at
    # Cargo discharged.
    elif event.kind == VesselEvent.Kind.DISCHARGE:
        # Running total.
        nomination.discharged_mt += event.quantity_mt or 0
    # Save the values.
    nomination.save(update_fields=["eta", "etd", "discharged_mt", "acks", "updated_at"])


def meant_vessel(trade: Trade, vessel_name: str) -> VesselNomination:
    """Purpose:  The vessel of a trade an email is about.
    Inputs:   trade - the chosen trade; vessel_name - the name in the email, from plain_name.
    Output:   the trade's only vessel, whatever the name; with several, the one with that name.
    Errors:   InvalidTransition when the trade has no vessel, or several and none has the name.
    Security: OWASP A04 - never a guess between two vessels.
    Scope:    defaults Q-S3-A06-1, Q-S4-A02-1
    """
    # Vessels in play.
    vessels = in_play(trade)
    # No vessel yet.
    if not vessels:
        # Plain sentence.
        refuse("This trade has no vessel yet. Link the vessel nomination first.", code="NO_VESSEL")
    # The only one, whatever the name.
    if len(vessels) == 1:
        # That one.
        return vessels[0]
    # With several, the one with the name.
    return named_vessel(vessels, vessel_name)


def named_vessel(vessels: list[VesselNomination], vessel_name: str) -> VesselNomination:
    """Purpose:  The vessel with a name among several.
    Inputs:   vessels - the vessels in play; vessel_name - the name in the email, from plain_name.
    Output:   the nomination, the newest when two have the name.
    Errors:   InvalidTransition when none has the name.
    Security: OWASP A04 - never a guess between two vessels.
    Scope:    default Q-S4-A02-1
    """
    # Those with the name.
    fits = [item for item in vessels if is_named(item, vessel_name)]
    # None of them.
    if not fits:
        # Plain sentence.
        refuse("This email names none of the trade's vessels, so it cannot be linked.", code="NO_VESSEL")
    # The vessel.
    return fits[0]


def voyage_of(trade: Trade, vessel_name: str) -> VesselNomination:
    """Purpose:  The open voyage of the trade a user chose for a follow-up email.
    Inputs:   trade - the chosen trade; vessel_name - the name as written in the email.
    Output:   its nomination in play.
    Errors:   InvalidTransition when the trade has no such vessel or its voyage is closed.
    Security: OWASP A04 - a closed voyage takes no more updates.
    Scope:    defaults Q-S3-A06-1, Q-S3-F01-1
    """
    # The vessel.
    nomination = meant_vessel(trade, plain_name(vessel_name))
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
    Scope:    BRD S3-W09, S3-A06; defaults Q-S3-A06-1 (unlinked list; nothing deleted), Q-S3-F01-1,
              Q-S3-M03-1
    """
    # A forwarded email takes effect only after a user confirms its trade (Q-S3-M03-1).
    if trade is None and forward_of(extraction.email) is not None:
        # Waits in the unlinked list.
        return None
    # Vessel name as written.
    name = review.values_of(extraction).get("vessel_name", "")
    # The chosen trade's vessel, else the one with that name.
    nomination = voyage_of(trade, name) if trade else target_of(name)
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
        "dateUnsure": event.date_unsure,
    }


def forwarder_of(event: VesselEvent) -> str | None:
    """Purpose:  Who forwarded the email of an event.
    Inputs:   event - the event with its email.
    Output:   the forwarder's address; None when the email was not forwarded.
    Errors:   none.
    Security: shown next to the original sender, which is only as true as the forwarded text.
    Scope:    default Q-S3-M03-1
    """
    # Only a forward has an original sender or an unsure date.
    return event.source_email.sender if event.original_sender or event.date_unsure else None


def email_parts(event: VesselEvent) -> dict:
    """Purpose:  When, from whom and from which mail a timeline event came.
    Inputs:   event - the event with its email.
    Output:   {"t", "from", "mailId", "forwardedBy"}; the event date and no sender without an email.
    Errors:   none.
    Security: a forwarded email shows who forwarded it next to the original sender it claims.
    Scope:    BRD S3-A07; default Q-S3-M03-1
    """
    # The email, if any.
    email = event.source_email
    # No email: the event date only.
    if email is None:
        # Parts.
        return {"t": when_text(event.event_at), "from": "", "mailId": None, "forwardedBy": None}
    # Parts from the email; a forward shows its original sender and date when readable.
    return {
        "t": when_text(event.original_at or email.received_at),
        "from": event.original_sender or email.sender,
        "mailId": f"in-{email.pk}",
        "forwardedBy": forwarder_of(event),
    }
