"""Module: vessels / nomination intake and linking.
A nomination email (body plus Q88) becomes a new nomination; a substitute is always a new
nomination and never overwrites the earlier one. It is linked to its trade by the contract
reference ("Ref Ctr ..."), else by the TC number, else it stays unlinked for a user (never guessed).
A nomination that arrives before the contract waits and links when Step 2 is approved (Q6).
Scope: SOW step 3; BRD S3-W01..S3-W03, S3-D01, S3-F09, S3-A01, S3-A02; defaults Q6, Q-S3-F09-1
"""

import re

from django.db.models import Q

from apps.core.audit import record_action
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.extraction.routing import link_email
from apps.masters.models import Vessel
from apps.trades.contract import mentions
from apps.trades.models import Trade
from apps.trades.values import first_number
from apps.vessels.compliance import capacity_unit, digits_of
from apps.vessels.models import VesselEvent, VesselNomination
from apps.vessels.records import as_datetime, current_nomination

# Contract reference as written in nomination emails, for example "Ref Ctr 520/123".
REF_CTR = re.compile(r"\bRef\.?\s*Ctr\.?\s*[:#]?\s*([A-Za-z0-9][A-Za-z0-9/\-]{2,40})", re.IGNORECASE)
# Most trades searched for a TC number.
TC_SEARCH_LIMIT = 500


def email_texts(extraction: Extraction) -> list[str]:
    """Purpose:  The subject and body of the email a reading came from.
    Inputs:   extraction - the reading.
    Output:   [subject, body]; empty texts when there is no email.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1
    """
    # The email, if any.
    email = extraction.email
    # Both texts.
    return [getattr(email, "subject", "") or "", getattr(email, "body_text", "") or ""]


def references(extraction: Extraction) -> list[str]:
    """Purpose:  Every contract reference a nomination gives, read value first.
    Inputs:   extraction - the nomination reading.
    Output:   distinct references in order; empty when none is written.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F09; default Q-S3-F09-1
    """
    # Value read by the extractor, then "Ref Ctr" in the subject and body.
    found = [
        review.values_of(extraction).get("contract_no", ""),
        *REF_CTR.findall("\n".join(email_texts(extraction))),
    ]
    # Distinct, non-empty, column-sized.
    return list(dict.fromkeys(ref.strip()[:80] for ref in found if ref.strip()))


def only_one(trades: list[Trade]) -> Trade | None:
    """Purpose:  Give the trade when exactly one matched; never pick among several.
    Inputs:   trades - the matching trades.
    Output:   the single trade, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1 (a person decides rather than the system guessing)
    """
    # Distinct trades by id.
    distinct = {trade.pk: trade for trade in trades}
    # One, or none.
    return next(iter(distinct.values())) if len(distinct) == 1 else None


def trade_by_reference(refs: list[str]) -> Trade | None:
    """Purpose:  The one trade whose contract reference is among the nomination's references.
    Inputs:   refs - references from the nomination.
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1 (first key: the contract reference)
    """
    # No reference, no match.
    if not refs:
        # Nothing to search.
        return None
    # Any reference, ignoring case.
    query = Q()
    # One condition per reference.
    for ref in refs:
        # Same reference.
        query |= Q(contract_reference__iexact=ref)
    # At most two are needed to know it is not one.
    return only_one(list(Trade.objects.exclude(contract_reference="").filter(query)[:2]))


def trade_by_tc(texts: list[str]) -> Trade | None:
    """Purpose:  The one trade whose TC number appears in the nomination.
    Inputs:   texts - references, subject and body.
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1 (second key: the TC number, as for Q3)
    """
    # Newest trades with a TC number.
    candidates = Trade.objects.exclude(tc_reference="").order_by("-created_at", "-pk")[:TC_SEARCH_LIMIT]
    # Every trade whose number appears; one is needed.
    return only_one([trade for trade in candidates if mentions(trade, texts)])


def new_nomination(extraction: Extraction, refs: list[str]) -> VesselNomination:
    """Purpose:  Store a new, unlinked nomination with the values read.
    Inputs:   extraction - the nomination reading; refs - its contract references.
    Output:   the saved nomination.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F01..S3-F06
    """
    # Values as read.
    values = review.values_of(extraction)
    # IMO digits.
    imo = digits_of(values.get("imo_number", ""))
    # Nomination row.
    return VesselNomination.objects.create(
        vessel=Vessel.objects.filter(imo_number=imo or None).first(),
        vessel_name=values.get("vessel_name", "")[:120],
        reference=next(iter(refs), ""),
        imo_number=imo,
        insurance_status=values.get("insurance_status", "")[:200],
        cargo_capacity_m3=cubic_metres(values.get("cargo_capacity_m3", "")),
        classification_society=values.get("classification_society", "")[:120],
        discharge_port=values.get("discharge_port", "")[:200],
        eta=as_datetime(values.get("eta", "")),
        extraction=extraction,
    )


def cubic_metres(text: str) -> int | None:
    """Purpose:  A capacity as a whole number of cubic metres, only when written in cubic metres.
    Inputs:   text - the capacity as read.
    Output:   the number, or None for another unit or no number.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F04; default Q-S3-F04-1 (no unit conversion)
    """
    # Other units are not stored in this column.
    if capacity_unit(text) != "m3":
        # Not cubic metres.
        return None
    # Number, if any.
    number = first_number(text)
    # Whole cubic metres.
    return int(number) if number is not None else None


def first_event(nomination: VesselNomination) -> None:
    """Purpose:  Put the nomination email on the vessel timeline.
    Inputs:   nomination - the new nomination.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-A07 (timeline from nomination to completion)
    """
    # The email it came with, if any.
    email = nomination.extraction.email if nomination.extraction else None
    # Timeline entry.
    VesselEvent.objects.create(
        nomination=nomination,
        kind=VesselEvent.Kind.NOMINATION,
        event_at=email.received_at if email else nomination.created_at,
        port=nomination.discharge_port,
        source_email=email,
        note=f"Vessel nomination: {nomination.vessel_name or 'name not found'}"[:300],
    )


def link(nomination: VesselNomination, trade: Trade | None, confirmed: bool = False) -> bool:
    """Purpose:  Link a nomination to a trade; an earlier pending nomination becomes substituted.
    Inputs:   nomination - the nomination; trade - the trade or None; confirmed - a user chose it.
    Output:   True when linked; False when it stays unlinked.
    Errors:   none.
    Security: OWASP A09 - the link and every substitution are in the trade's history.
    Scope:    BRD S3-F09; defaults Q6, Q-S3-F09-1; a substitute never overwrites (S3-O01)
    """
    # The trade's nomination in play, if any.
    current = current_nomination(trade)
    # No trade, or the vessel is already approved: a person decides.
    if trade is None or (current and current.status == VesselNomination.Status.APPROVED):
        # Kept unlinked; the history of the trade says so when there is one.
        note = f"Vessel nomination not linked to a trade yet: {nomination.vessel_name or 'name not found'}"
        # History entry.
        record_action(None, "NOMINATION_UNLINKED", trade or nomination, note)
        # Not linked.
        return False
    # An earlier pending nomination is kept as substituted.
    VesselNomination.objects.filter(trade=trade, status=VesselNomination.Status.PENDING).update(
        status=VesselNomination.Status.REPLACED
    )
    # Link.
    nomination.trade, nomination.link_confirmed = trade, confirmed
    # Save two columns.
    nomination.save(update_fields=["trade", "link_confirmed", "updated_at"])
    # The email shows its trade in the mailbox.
    link_email(nomination.extraction, trade)
    # Linked.
    return True


def on_vessel_nomination(extraction: Extraction, trade: Trade | None = None) -> VesselNomination:
    """Purpose:  Store a nomination email and link it to its trade when exactly one trade matches.
    Inputs:   extraction - the nomination reading; trade - the trade a user chose on a hand upload
              (for example a Q88), else None.
    Output:   the new nomination, linked or not.
    Errors:   none.
    Security: OWASP A09 - the system action is audited.
    Scope:    BRD S3-W01, S3-A01, S3-A02, S3-F09; defaults Q6, Q-S3-A02-1, Q-S3-F09-1
    """
    # References written in the nomination.
    refs = references(extraction)
    # New nomination; a substitute never overwrites.
    nomination = new_nomination(extraction, refs)
    # First timeline entry.
    first_event(nomination)
    # A user's choice, else the contract reference, else the TC number.
    found = trade or trade_by_reference(refs) or trade_by_tc(refs + email_texts(extraction))
    # Linked only to a single match; a user's choice counts as confirmed.
    if link(nomination, found, confirmed=trade is not None):
        # History of the trade.
        record_action(None, "VESSEL_NOMINATED", nomination, f"Nomination received: {nomination.vessel_name}")
    # The nomination.
    return nomination


def link_waiting(trade: Trade, _user) -> None:
    """Purpose:  Hook on Step 2 approval: link nominations that waited for this contract reference.
    Inputs:   trade - the trade whose contract was just approved; _user - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q6 (stored first, linked when possible)
    """
    # Without a reference nothing can match.
    if not trade.contract_reference:
        # Nothing to link.
        return
    # Waiting nominations with this reference, oldest first so the newest ends up current.
    waiting = VesselNomination.objects.filter(
        trade__isnull=True, status=VesselNomination.Status.PENDING, reference__iexact=trade.contract_reference
    ).order_by("pk")
    # Link each in turn.
    for nomination in waiting:
        # Same rules as on arrival.
        link(nomination, trade)
