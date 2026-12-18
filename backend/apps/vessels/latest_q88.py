"""Module: vessels / a Q88 that arrives after its nomination.
A later document about the same vessel joins the open nomination instead of taking its place. The
Q88 value is the one in use; where the vessel name or the IMO number differ, or a user had typed
another value, both are shown and the user picks. Unlinking the Q88 puts the first reading back.
Scope: SOW step 3; BRD S3-W02, S3-W03, S3-A04; defaults Q-S3-A04-1, Q-S3-A02-1, Q-S3-A02-2
"""

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.extraction import review
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.routing import link_email
from apps.trades.links import is_same_number
from apps.trades.models import Trade
from apps.vessels.columns import columns_of
from apps.vessels.compliance import digits_of
from apps.vessels.models import VesselEvent, VesselNomination
from apps.vessels.records import in_play, plain_name
from apps.vessels.timeline import LIVE_LIMIT, recount

# How the two compared values are brought to one form (Q-S3-A04-1).
COMPARED = {"vessel_name": plain_name, "imo_number": digits_of}
# What one field keeps from the earlier reading when the Q88 does not give it.
KEPT = ("extracted_value", "edited_value", "confidence", "source_hint", "review", "worked")


def same_vessel(nomination: VesselNomination, values: dict[str, str]) -> bool:
    """Purpose:  Say whether a reading is about the vessel of a nomination.
    Inputs:   nomination - the nomination; values - the values read.
    Output:   True when the name or the IMO number agrees.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1 (the other value may differ; it is then flagged)
    """
    # Both, brought to one form.
    name, imo = plain_name(values.get("vessel_name", "")), digits_of(values.get("imo_number", ""))
    # Same name; an empty one never matches.
    same_name = bool(name) and name == plain_name(nomination.vessel_name)
    # One of the two is enough.
    return same_name or (bool(imo) and imo == nomination.imo_number)


def names_no_vessel(values: dict[str, str]) -> bool:
    """Purpose:  Say whether a reading gives neither a vessel name nor an IMO number.
    Inputs:   values - the values read.
    Output:   True for a file that could not be read, for example an old Word file.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-2 (the file is stored and the user enters the fields by hand)
    """
    # Neither of the two.
    return not (values.get("vessel_name") or values.get("imo_number"))


def is_open(nomination: VesselNomination | None) -> bool:
    """Purpose:  Say whether a nomination still waits for the Trade team.
    Inputs:   nomination - the nomination, or None.
    Output:   True when it is pending.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1
    """
    # Pending only.
    return nomination is not None and nomination.status == VesselNomination.Status.PENDING


def open_match(extraction: Extraction, trade: Trade | None, refs: list[str]) -> VesselNomination | None:
    """Purpose:  The pending nomination a new reading belongs to.
    Inputs:   extraction - the new reading; trade - its trade, or None when no trade was found; refs -
              the contract references it gives.
    Output:   the nomination, or None when the reading is a new nomination.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-A04-1, Q-S3-A02-2
    """
    # Values read.
    values = review.values_of(extraction)
    # Without a trade: by the vessel alone.
    if trade is None:
        # The single one, or none.
        return only_pending(extraction, values, refs)
    # Pending vessels of the trade.
    waiting = list(filter(is_open, in_play(trade)))
    # A file that names no vessel can be about any of them; else the same vessel only.
    fits = waiting if names_no_vessel(values) else matching(waiting, values)
    # Only when there is no doubt.
    return single(fits)


def matching(nominations, values: dict[str, str]) -> list[VesselNomination]:
    """Purpose:  The nominations of the vessel a reading names.
    Inputs:   nominations - the nominations to look in; values - the values read.
    Output:   those whose name or IMO number agrees.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1
    """
    # By name or IMO number.
    return [item for item in nominations if same_vessel(item, values)]


def single(found: list[VesselNomination]) -> VesselNomination | None:
    """Purpose:  The one nomination in a list.
    Inputs:   found - the nominations that fit.
    Output:   the nomination, or None for none or several.
    Errors:   none.
    Security: OWASP A04 - never a guess between two.
    Scope:    default Q-S3-A04-1
    """
    # Exactly one.
    return found[0] if len(found) == 1 else None


def same_contract(nomination: VesselNomination, refs: list[str]) -> bool:
    """Purpose:  Say whether a nomination can be for the contract a reading names.
    Inputs:   nomination - the nomination; refs - the contract references of the reading.
    Output:   True when the reading names no contract, or the contract of the nomination.
    Errors:   none.
    Security: OWASP A04 - one ship can be nominated for two contracts; the second never changes the first.
    Scope:    default Q-S3-A04-1
    """
    # With or without the seller's prefix.
    return not refs or any(is_same_number(nomination.reference, ref) for ref in refs)


def only_pending(extraction: Extraction, values: dict[str, str], refs: list[str]) -> VesselNomination | None:
    """Purpose:  The one pending nomination of a vessel, whatever its trade.
    Inputs:   extraction - the new reading; values - its values; refs - its contract references.
    Output:   the nomination when exactly one fits, else None.
    Errors:   none.
    Security: see same_contract.
    Scope:    default Q-S3-A04-1 (more than one is for a user to decide)
    """
    # Every other pending nomination, newest first.
    waiting = (
        VesselNomination.objects.filter(status=VesselNomination.Status.PENDING)
        .exclude(extraction=extraction)
        .order_by("-pk")[:LIVE_LIMIT]
    )
    # Those of the same vessel and contract, and only a single one.
    return single([item for item in matching(waiting, values) if same_contract(item, refs)])


def attach(nomination: VesselNomination, extraction: Extraction, confirmed: bool) -> VesselNomination:
    """Purpose:  Make a later Q88 the reading of an open nomination.
    Inputs:   nomination - the open nomination; extraction - the Q88 reading; confirmed - a user
              chose the trade.
    Output:   the nomination.
    Errors:   none.
    Security: OWASP A09 - the earlier reading is kept and the step is in the history.
    Scope:    default Q-S3-A04-1
    """
    # A record this reading had while it waited is not needed.
    extraction.nominations.filter(trade=None).delete()
    # Values the Q88 does not give, and differences for the user.
    carry_over(nomination.extraction, extraction)
    # The Q88 is the reading now; the earlier one is kept.
    nomination.earlier_extraction, nomination.extraction = nomination.extraction, extraction
    # A user's choice confirms the link.
    nomination.link_confirmed = nomination.link_confirmed or confirmed
    # Record in line with the reading.
    refresh(nomination)
    # On the timeline.
    note_arrival(nomination, extraction)
    # The email or file shows its trade.
    link_email(extraction, nomination.trade)
    # The nomination.
    return nomination


def carry_over(earlier: Extraction | None, later: Extraction) -> None:
    """Purpose:  Bring the earlier reading's values into the Q88 reading, field by field.
    Inputs:   earlier - the first reading, or None; later - the Q88 reading.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-A04-1, Q-S3-A02-1 (no value a user typed is lost)
    """
    # A nomination typed by hand has no earlier reading.
    if earlier is None:
        # Nothing to bring.
        return
    # Earlier fields that have a value, by key.
    before = {field.key: field for field in earlier.fields.all() if field.final_value}
    # The same fields of the Q88.
    for field in later.fields.filter(key__in=before):
        # One field.
        join_field(before[field.key], field)
        # Saved.
        field.save()


def join_field(before: ExtractedField, field: ExtractedField) -> None:
    """Purpose:  Join one field of the two readings.
    Inputs:   before - the earlier field, with a value; field - the Q88 field, changed in place.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-A04-1, Q2
    """
    # The Q88 does not give it: everything as it was.
    if not field.extracted_value:
        # Each column.
        for column in KEPT:
            # Copied.
            setattr(field, column, getattr(before, column))
    # Both give it and they differ where it matters.
    elif differs(before, field):
        # Shown next to the Q88 value until the user picks.
        field.body_value = before.final_value


def differs(before: ExtractedField, field: ExtractedField) -> bool:
    """Purpose:  Say whether the user must choose between the earlier value and the Q88 value.
    Inputs:   before - the earlier field; field - the Q88 field.
    Output:   True for another vessel name or IMO number, or another value than the user typed.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A04-1
    """
    # How this field is compared.
    form = COMPARED.get(field.key, str.strip)
    # Compared fields always count, others only after a user's edit.
    counts = field.key in COMPARED or before.review == ExtractedField.Review.EDITED
    # Another value.
    return counts and form(before.final_value) != form(field.extracted_value)


def refresh(nomination: VesselNomination) -> None:
    """Purpose:  Bring the record in line with the reading it has now.
    Inputs:   nomination - the nomination with its new reading.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a reason given for earlier values never covers the new ones.
    Scope:    defaults Q-S3-A02-1, Q-S3-A06-2 (an accepted port change stays)
    """
    # Columns from the values in use.
    columns = columns_of(review.values_of(nomination.extraction))
    # A port change the user accepted is newer than any document.
    if nomination.events.filter(kind=VesselEvent.Kind.PORT_CHANGE, accepted_at__isnull=False).exists():
        # Port as accepted.
        columns["discharge_port"] = nomination.discharge_port
    # Another port as written needs a new choice.
    if columns["discharge_port"] != nomination.discharge_port:
        # No port chosen.
        nomination.port = None
    # Each column.
    for column, content in columns.items():
        # New content.
        setattr(nomination, column, content)
    # Reasons start again.
    nomination.acks = {}
    # Save the record.
    nomination.save()
    # Latest dates and total from the timeline.
    recount(nomination)


def note_arrival(nomination: VesselNomination, extraction: Extraction) -> None:
    """Purpose:  Put the Q88 on the vessel timeline and in the history.
    Inputs:   nomination - the nomination; extraction - the Q88 reading.
    Output:   none.
    Errors:   none.
    Security: OWASP A09.
    Scope:    BRD S3-A07
    """
    # Its email, if it came by email.
    email = extraction.email
    # Timeline entry.
    event = VesselEvent.objects.create(
        nomination=nomination,
        kind=VesselEvent.Kind.OTHER,
        event_at=email.received_at if email else extraction.created_at,
        source_email=email,
        extraction=extraction,
        note=f"Vessel document received: {nomination.vessel_name or 'name not found'}"[:300],
    )
    # History line.
    record_action(None, "VESSEL_DOCUMENT_ADDED", nomination, event.note)


def give_back(extraction: Extraction) -> bool:
    """Purpose:  Take a later Q88 off its nomination before a user links it elsewhere.
    Inputs:   extraction - the reading to take off.
    Output:   True when the reading was a later Q88 and the first reading is back in use.
    Errors:   InvalidTransition when the vessel is decided, or when this is the first reading and a
              later Q88 is in use.
    Security: OWASP A04 - a decided vessel does not change.
    Scope:    defaults Q-S3-F09-1, Q-S3-A04-1
    """
    # The first reading cannot leave while a later one is in use.
    if VesselNomination.objects.filter(earlier_extraction=extraction).exists():
        # Plain sentence.
        refuse("A later Q88 belongs to this nomination. Unlink that document first.", code="Q88_IN_USE")
    # The nomination that uses this later reading.
    nomination = extraction.nominations.filter(earlier_extraction__isnull=False).first()
    # Not a later Q88.
    if nomination is None:
        # Nothing done here.
        return False
    # Decided vessels do not change.
    if not is_open(nomination):
        # Plain sentence.
        refuse("This vessel is already decided. Its document cannot be moved.")
    # First reading back.
    first_reading_back(nomination)
    # Done.
    return True


def first_reading_back(nomination: VesselNomination) -> None:
    """Purpose:  Use the first reading of a nomination again.
    Inputs:   nomination - the open nomination with a later Q88.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the history says so.
    Scope:    default Q-S3-A04-1
    """
    # The arrival of the Q88 leaves the timeline.
    nomination.events.filter(extraction=nomination.extraction).delete()
    # First reading back.
    nomination.extraction, nomination.earlier_extraction = nomination.earlier_extraction, None
    # Record in line again.
    refresh(nomination)
    # History line.
    record_action(
        None, "VESSEL_DOCUMENT_REMOVED", nomination, f"Document taken off: {nomination.vessel_name}"
    )
