"""Module: vessels / Step 3 rules for the step engine.
What approval of Step 3 needs (a linked nomination, every vessel field checked, every flagged or
check-by-hand line accepted with a reason) and what approval, rejection and reopening do to the
nomination. Also plugs the nomination's fields into the shared field commands (doc "q88").
Every hook does nothing when the trade has no nomination, because later-step hooks run on every
reopen of an earlier step.
Scope: SOW step 3; BRD S3-A02, S3-A05, S3-W07; defaults Q6, Q-S3-A02-1, Q-S3-A05-1
"""

from django.utils import timezone

from apps.core.roles import Area
from apps.extraction import review
from apps.extraction.models import ExtractedField, Extraction
from apps.trades import fields, steps
from apps.trades.detail import register_card, register_section
from apps.trades.models import Trade
from apps.vessels import port_choice
from apps.vessels.checklist import field_reasons, open_lines
from apps.vessels.columns import follow_field
from apps.vessels.commands import (
    nomination_for,
    not_accept,
    not_done,
    register_commands,
)
from apps.vessels.fleet import open_nomination, vessel_label
from apps.vessels.intake import link_waiting
from apps.vessels.models import VesselNomination
from apps.vessels.records import in_play
from apps.vessels.views import card, section


def ready(trade: Trade) -> list[str]:
    """Purpose:  Reasons Step 3 cannot be approved yet.
    Inputs:   trade - the trade.
    Output:   reasons; empty when ready.
    Errors:   none.
    Security: OWASP A04 - the state is checked on the server.
    Scope:    BRD S3-A05; defaults Q-S3-A02-1, Q-S3-A05-1, Q-S3-F06-1
    """
    # Vessels in play.
    vessels = in_play(trade)
    # Nothing linked.
    if not vessels:
        # Plain reason.
        return ["No vessel nomination is linked to this trade yet."]
    # One vessel: its reasons as they are.
    if len(vessels) == 1:
        # No name needed.
        return vessel_reasons(vessels[0])
    # Several: each reason with its vessel.
    return [f"{vessel_label(item)}: {reason}" for item in vessels for reason in vessel_reasons(item)]


def vessel_reasons(nomination: VesselNomination) -> list[str]:
    """Purpose:  Reasons one vessel cannot be approved yet.
    Inputs:   nomination - a vessel in play.
    Output:   reasons; empty when ready.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S3-A02-1, Q-S3-A05-1, Q-S3-F06-1, Q-S4-A02-1
    """
    # Fields and the port choice first.
    reasons = field_reasons(nomination) + port_choice.reasons(nomination)
    # Then the lines without a reason.
    names = ", ".join(line.name for line in open_lines(nomination))
    # Both, when they apply.
    return reasons + ([f"Accept each flagged or check-by-hand line with a reason: {names}."] if names else [])


def approved(trade: Trade, user) -> None:
    """Purpose:  Hook: every vessel in play is approved; its reading is confirmed.
    Inputs:   trade; user - who approved.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who approved and when are kept.
    Scope:    BRD S3-A05
    """
    # All vessels of the contract together.
    for nomination in in_play(trade):
        # Decision.
        nomination.status, nomination.decided_by = VesselNomination.Status.APPROVED, user
        # When.
        nomination.decided_at = timezone.now()
        # Save.
        nomination.save()
        # Reading confirmed by the approver.
        review.close(nomination.extraction, Extraction.Status.CONFIRMED, user)


def rejected(trade: Trade, reason: str, user) -> None:
    """Purpose:  Hook on rejectStep 3: no vessel in play is accepted. One of several: rejectVessel.
    Inputs:   trade; reason - why; user - who decided.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-W07 (the seller must nominate another vessel; no email is sent)
    """
    # Pending ones only.
    for nomination in trade.nominations.filter(status=VesselNomination.Status.PENDING):
        # Same record as rejectVessel.
        not_accept(nomination, reason, user)


def reopened(trade: Trade, user) -> None:
    """Purpose:  Hook: approved vessels go back to pending when Step 3 or an earlier step reopens.
    Inputs:   trade; user - who reopened.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3
    """
    # Only approved ones change.
    for nomination in trade.nominations.filter(status=VesselNomination.Status.APPROVED):
        # Back to pending; the decision fields clear.
        nomination.status, nomination.decided_by, nomination.decided_at = (
            VesselNomination.Status.PENDING,
            None,
            None,
        )
        # Save.
        nomination.save()
        # Reading open for review again.
        review.close(nomination.extraction, Extraction.Status.READY, user)


def field_nomination(trade: Trade, body: dict) -> VesselNomination:
    """Purpose:  The nomination a vessel field command is about.
    Inputs:   trade; body - "nomination" to pick one other than the one in play.
    Output:   the nomination.
    Errors:   NotFound.
    Security: OWASP A01 - only this trade's own nominations are found.
    Scope:    BRD S3-A02
    """
    # The nomination named, else the one in play.
    return nomination_for(trade, body) if body.get("nomination") else open_nomination(trade)


def field_changed(trade: Trade, body: dict) -> None:
    """Purpose:  Copy a corrected vessel value to the vessel record.
    Inputs:   trade; body - the field command.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-1 (the LC draft uses the corrected name and IMO number)
    """
    # One field only.
    follow_field(field_nomination(trade, body), body["key"])


def open_field(trade: Trade, body: dict) -> ExtractedField:
    """Purpose:  The vessel field a field command names (doc "q88"), until the vessel is approved.
    Inputs:   trade; body - "key", and "nomination" to pick one other than the one in play.
    Output:   the field.
    Errors:   InvalidTransition after Step 3; NotFound.
    Security: OWASP A01 - only fields of this trade's own nominations are found.
    Scope:    BRD S3-A02; defaults Q-S3-A02-1, Q6 (a nomination may be reviewed before Step 3 opens)
    """
    # Before approval only.
    not_done(trade)
    # Field through the review engine.
    return review.field_of(field_nomination(trade, body).extraction, body["key"])


def register_step() -> None:
    """Purpose:  Tell the engines about Step 3: commands, field document, rules, hooks and screen parts.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: none.
    Scope:    ADR-001
    """
    # Step 3 commands.
    register_commands()
    # Vessel fields reviewed through the shared field commands.
    choices = {port_choice.KEY: port_choice.choose}
    # A field with no value is filled, never only ticked (Q-S3-M01-1).
    doc = fields.ReviewedDoc(Area.VESSEL, open_field, choices, field_changed, needs_value=True)
    # Plugged in.
    fields.register_doc("q88", doc)
    # Rules of the step, set on the existing object.
    rules = steps.RULES[3]
    # What blocks approval.
    rules.ready = ready
    # What approval, rejection and reopening do.
    rules.on_approved.append(approved)
    # Rejection.
    rules.on_rejected = rejected
    # Reopening.
    rules.on_reopened.append(reopened)
    # A nomination waiting for its contract links when Step 2 is approved (Q6).
    steps.RULES[2].on_approved.append(link_waiting)
    # Trade card and detail.
    register_card(card)
    # Detail sections.
    register_section(section)
