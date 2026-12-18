"""Module: vessels / nomination intake and linking.
A nomination email (body plus Q88) becomes a new nomination; a substitute is always a new
nomination and never overwrites the earlier one. It is linked to its trade by the contract
reference ("Ref Ctr ..."), else by the TC number, else it stays unlinked for a user (never guessed).
A nomination that arrives before the contract waits and links when Step 2 is approved (Q6).
Scope: SOW step 3; BRD S3-W01..S3-W03, S3-D01, S3-F09, S3-A01, S3-A02; defaults Q6, Q-S3-F09-1
"""

import re

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.extraction.routing import link_email
from apps.trades.links import trade_by_contract, trade_by_tc, written_in
from apps.trades.models import Trade
from apps.vessels import latest_q88
from apps.vessels.columns import columns_of
from apps.vessels.fleet import decided, replace_earlier
from apps.vessels.models import VesselEvent, VesselNomination
from apps.vessels.records import current_nomination, in_play
from apps.vessels.timeline import forget_lines

# Checklist lines that compare the vessel with the contract.
CONTRACT_LINES = ("capacity", "port")
# Contract reference as written in nomination emails, for example "Ref Ctr 520/123".
REF_CTR = re.compile(r"\bRef\.?\s*Ctr\.?\s*[:#]?\s*([A-Za-z0-9][A-Za-z0-9/\-]{2,40})", re.IGNORECASE)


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
    # Nomination row.
    return VesselNomination.objects.create(
        reference=next(iter(refs), ""), extraction=extraction, **columns_of(values)
    )


def first_seen(extraction: Extraction, refs: list[str]) -> VesselNomination:
    """Purpose:  Store a new nomination with its first timeline entry.
    Inputs:   extraction - the nomination reading; refs - its contract references.
    Output:   the saved nomination.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F01..S3-F06, S3-A07
    """
    # New record.
    nomination = new_nomination(extraction, refs)
    # First timeline entry.
    first_event(nomination)
    # The nomination.
    return nomination


def detach(extraction: Extraction, _user) -> None:
    """Purpose:  Take a nomination off its trade before a user links it to another one.
    Inputs:   extraction - the nomination reading; _user - unused.
    Output:   none.
    Errors:   InvalidTransition when the vessel is already decided.
    Security: OWASP A04 - a decided vessel is never moved; A09 - the history keeps it.
    Scope:    default Q-S3-F09-1 (a user links it by hand)
    """
    # A later Q88 only leaves its nomination, which keeps its first reading.
    if latest_q88.give_back(extraction):
        # Done.
        return
    # The linked record of this reading.
    nomination = extraction.nominations.filter(trade__isnull=False).select_related("trade").first()
    # Nothing linked.
    if nomination is None:
        # Done.
        return
    # Decided vessels do not move.
    if nomination.status in (VesselNomination.Status.APPROVED, VesselNomination.Status.REJECTED):
        # Plain sentence.
        refuse(f"This vessel is already decided on trade {nomination.trade_id}. It cannot be moved.")
    # Trade it leaves.
    trade = nomination.trade
    # History of that trade.
    record_action(None, "NOMINATION_UNLINKED", trade, f"Vessel taken off: {nomination.vessel_name}")
    # Waits without a trade for a user, open for review again.
    nomination.trade, nomination.link_confirmed, nomination.taken_off = None, False, True
    # Pending again.
    nomination.status = VesselNomination.Status.PENDING
    # Save.
    nomination.save()
    # The vessel it had taken the place of is back in play.
    restore_earlier(trade)


def restore_earlier(trade: Trade) -> None:
    """Purpose:  Bring back the nomination a wrongly linked one had substituted.
    Inputs:   trade - the trade.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1
    """
    # Newest substituted one, only when none is in play.
    earlier = trade.nominations.filter(status=VesselNomination.Status.REPLACED).order_by("-pk").first()
    # Nothing to bring back.
    if earlier is None or current_nomination(trade) is not None:
        # Done.
        return
    # Waits for a decision again.
    earlier.status = VesselNomination.Status.PENDING
    # Save.
    earlier.save(update_fields=["status", "updated_at"])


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
    Scope:    BRD S3-F09; defaults Q6, Q-S3-F09-1, Q-S4-A02-1; a substitute never overwrites (S3-O01)
    """
    # No trade, or the vessel is already approved: a person decides.
    if trade is None or decided(trade):
        # Kept unlinked; the history of the trade says so when there is one.
        note = f"Vessel nomination not linked to a trade yet: {nomination.vessel_name or 'name not found'}"
        # History entry.
        record_action(None, "NOMINATION_UNLINKED", trade or nomination, note)
        # Not linked.
        return False
    # The one earlier pending nomination is kept as substituted.
    replace_earlier(trade)
    # Beside the vessels a user kept, if any.
    nomination.kept = bool(in_play(trade))
    # Link.
    nomination.trade, nomination.link_confirmed, nomination.taken_off = trade, confirmed, False
    # Save these columns.
    nomination.save(update_fields=["trade", "link_confirmed", "kept", "taken_off", "updated_at"])
    # The email shows its trade in the mailbox.
    link_email(nomination.extraction, trade)
    # Linked.
    return True


def named_trade(extraction: Extraction, refs: list[str]) -> Trade | None:
    """Purpose:  The single trade a nomination names, by contract reference, else by TC number.
    Inputs:   extraction - the nomination reading; refs - its contract references.
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F09-1
    """
    # Contract reference first, then the TC number in the subject or body.
    return trade_by_contract(refs) or trade_by_tc(refs + email_texts(extraction))


def on_vessel_nomination(extraction: Extraction, trade: Trade | None = None) -> VesselNomination:
    """Purpose:  Store a nomination email and link it to its trade when exactly one trade matches.
    Inputs:   extraction - the nomination reading; trade - the trade a user chose on a hand upload
              (for example a Q88), else None.
    Output:   the new nomination, linked or not; the open one when this is a later Q88 of its vessel.
    Errors:   none.
    Security: OWASP A09 - the system action is audited.
    Scope:    BRD S3-W01, S3-A01, S3-A02, S3-F09; defaults Q6, Q-S3-A02-1, Q-S3-F09-1, Q-S3-A04-1
    """
    # References written in the nomination.
    refs = references(extraction)
    # A user's choice, else the single trade the nomination names.
    found = trade or named_trade(extraction, refs)
    # A later document about a vessel that is already nominated and still open.
    earlier = latest_q88.open_match(extraction, found, refs)
    # It joins that nomination.
    if earlier is not None:
        # Compared with the first reading.
        return latest_q88.attach(earlier, extraction, confirmed=trade is not None)
    # The record of this reading when it waited unlinked, else a new one; a substitute never overwrites.
    nomination = extraction.nominations.filter(trade=None).first() or first_seen(extraction, refs)
    # Linked only to a single match; a user's choice counts as confirmed.
    if link(nomination, found, confirmed=trade is not None):
        # History of the trade.
        record_action(None, "VESSEL_NOMINATED", nomination, f"Nomination received: {nomination.vessel_name}")
    # The nomination.
    return nomination


def forget_contract_lines(nomination: VesselNomination) -> None:
    """Purpose:  Withdraw the reasons of the two lines that compare the vessel with the contract.
    Inputs:   nomination - a vessel in play.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a reason given before the contract was approved never covers its values.
    Scope:    defaults Q6, Q-S3-A05-1
    """
    # Every other reason stays.
    forget_lines(nomination, CONTRACT_LINES)
    # Save two columns.
    nomination.save(update_fields=["acks", "updated_at"])


def link_waiting(trade: Trade, _user) -> None:
    """Purpose:  Hook on Step 2 approval: link nominations that waited for this contract reference.
    Inputs:   trade - the trade whose contract was just approved; _user - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q6 (stored first, linked when possible)
    """
    # Reasons given before the contract was approved do not cover its quantity and port.
    for vessel in in_play(trade):
        # Each vessel of the contract.
        forget_contract_lines(vessel)
    # Without a reference nothing can match.
    if not trade.contract_reference:
        # Nothing to link.
        return
    # Waiting nominations with this reference, oldest first so the newest ends up current. One that a user
    # took off a trade waits for a user.
    waiting = VesselNomination.objects.filter(
        trade__isnull=True, taken_off=False, status=VesselNomination.Status.PENDING
    ).filter(written_in("reference", trade.contract_reference))
    # Link each in turn.
    for nomination in waiting.order_by("pk"):
        # Same rules as on arrival.
        link(nomination, trade)
