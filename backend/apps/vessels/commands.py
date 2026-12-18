"""Module: vessels / Step 3 commands.
What a Trade team user does on Step 3: confirm or choose a nomination's link, accept a flagged or
check-by-hand line with a reason, record that a vessel is not accepted (no email is sent), accept a
port change and close the voyage. Role checks and audit rows are done by the command engine.
Scope: SOW step 3; BRD S3-W07, S3-F06, S3-F09, S3-A05..S3-A07;
defaults Q-S3-A05-1, Q-S3-A06-2, Q-S3-A07-1, Q-S3-F09-1
"""

from django.db.models import Q
from django.utils import timezone

from apps.core.engines.commands import Command, fixed_area, refuse, register
from apps.core.errors import NotFound, ValidationFailed
from apps.core.roles import Area
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.trades import steps
from apps.trades.models import Trade
from apps.vessels.checklist import line_to_accept
from apps.vessels.fleet import keep, open_nomination
from apps.vessels.intake import link
from apps.vessels.models import VesselEvent, VesselNomination

# Longest reason kept, the size of the audit note.
REASON_MAX = 300
# Most digits a record id may have.
ID_MAX_DIGITS = 18
# The step these commands belong to.
VESSEL_STEP = 3


def record_id(body: dict, key: str) -> int:
    """Purpose:  Read a record id from a command body.
    Inputs:   body - the command body; key - the key holding the id.
    Output:   the id as a number.
    Errors:   ValidationFailed when it is not a whole number.
    Security: OWASP A03 - only digits select a record.
    Scope:    ADR-001
    """
    # Text form of the id.
    text = str(body.get(key, ""))
    # Digits only, of a sane length.
    if not text.isdigit() or len(text) > ID_MAX_DIGITS:
        # Plain message.
        raise ValidationFailed(code="ID_INVALID", message="This record was not found.")
    # The id.
    return int(text)


def not_done(trade: Trade) -> None:
    """Purpose:  Stop a nomination change once Step 3 is approved.
    Inputs:   trade - the trade.
    Output:   none.
    Errors:   InvalidTransition (409) after Step 3.
    Security: OWASP A04 - no change behind an approval.
    Scope:    default Q6 (a nomination may be reviewed before Step 3 opens)
    """
    # Later than Step 3 means the vessel is approved.
    if steps.current_step(trade) > VESSEL_STEP:
        # Plain sentence.
        refuse("The vessel is already approved. Reopen Step 3 to change it.", code="STEP_DONE")


def nomination_for(trade: Trade, body: dict, unlinked_too: bool = False) -> VesselNomination:
    """Purpose:  The nomination a command names: one of the trade's own, or an unlinked one.
    Inputs:   trade - the trade; body - with "nomination"; unlinked_too - unlinked ones may be chosen.
    Output:   the nomination.
    Errors:   ValidationFailed for a bad id; NotFound when it is not the trade's.
    Security: OWASP A01 - another trade's nomination is never reached.
    Scope:    BRD S3-F09
    """
    # The trade's own, and unlinked ones when allowed.
    scope = Q(trade=trade) | Q(trade__isnull=True) if unlinked_too else Q(trade=trade)
    # Look it up inside that scope.
    found = VesselNomination.objects.filter(scope, pk=record_id(body, "nomination")).first()
    # Missing or someone else's.
    if found is None:
        # Plain message.
        raise NotFound(code="NOMINATION_NOT_FOUND", message="This nomination was not found.")
    # Found.
    return found


def confirm_link(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command confirmNominationLink: confirm the link, or link an unlinked nomination here.
    Inputs:   trade; body {"nomination"}; _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition after Step 3 or for a decided nomination; NotFound.
    Security: OWASP A01 - see nomination_for.
    Scope:    BRD S3-F09; defaults Q6, Q-S3-F09-1 (a user links it by hand)
    """
    # Before approval only.
    not_done(trade)
    # The nomination.
    nomination = nomination_for(trade, body, unlinked_too=True)
    # Only a nomination still waiting.
    if nomination.status != VesselNomination.Status.PENDING:
        # Plain sentence.
        refuse("Only a pending nomination can be linked.")
    # Unlinked: link it now as chosen by the user, by the same rules as on arrival.
    if nomination.trade_id is None and not link(nomination, trade, confirmed=True):
        # Plain sentence.
        refuse("This nomination cannot be linked to this trade now.")
    # Mark the link as confirmed by a person.
    VesselNomination.objects.filter(pk=nomination.pk).update(link_confirmed=True)
    # Audit sentence.
    return f"Confirmed the link of nomination {nomination.pk} ({nomination.vessel_name})"


def reason_text(value) -> str:
    """Purpose:  Check a reason a user typed.
    Inputs:   value - the body value.
    Output:   the trimmed reason.
    Errors:   ValidationFailed when it is not text, empty or too long.
    Security: OWASP A03 - text only, limited size.
    Scope:    default Q-S3-A05-1
    """
    # Text of limited size only.
    if not isinstance(value, str) or not value.strip() or len(value) > REASON_MAX:
        # Plain message.
        raise ValidationFailed(code="REASON_REQUIRED", message="Give a reason of up to 300 characters.")
    # Trimmed.
    return value.strip()


def ack_condition(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command ackCondition: accept a flagged or check-by-hand line with a reason, or withdraw it.
    Inputs:   trade; body {"rule", "reason" (null withdraws), "nomination" with several vessels}; _user.
    Output:   audit sentence with the reason.
    Errors:   InvalidTransition after Step 3 or when the line is a pass; NotFound.
    Security: OWASP A09 - the reason is kept in the audit trail.
    Scope:    BRD S3-A05; defaults Q-S3-A05-1, Q6 (reviewed before Step 3 opens)
    """
    # Before approval only.
    not_done(trade)
    # The vessel and the line named.
    nomination, rule = vessel_of(trade, body), str(body["rule"])[:64]
    # Withdraw.
    if body["reason"] is None:
        # Forget the acceptance.
        nomination.acks.pop(rule, None)
        # Save and say so.
        return save_acks(nomination, f"Withdrew acceptance of {rule}")
    # Only a line that is not a pass can be accepted.
    line = line_to_accept(nomination, rule)
    # Unknown or passing line.
    if line is None:
        # Plain sentence.
        refuse("Only a flagged or check-by-hand line can be accepted.")
    # Keep the reason.
    nomination.acks[rule] = reason_text(body["reason"])
    # Save and say so.
    return save_acks(nomination, f"Accepted {line.name} ({line.actual}): {nomination.acks[rule]}")


def save_acks(nomination: VesselNomination, sentence: str) -> str:
    """Purpose:  Save a nomination's accepted lines.
    Inputs:   nomination - the nomination; sentence - the audit sentence.
    Output:   the sentence.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A05-1
    """
    # Save two columns.
    nomination.save(update_fields=["acks", "updated_at"])
    # Audit sentence.
    return sentence


def vessel_of(trade: Trade, body: dict) -> VesselNomination:
    """Purpose:  The vessel in play a command is about.
    Inputs:   trade - the trade; body - with "nomination" when the trade has several vessels.
    Output:   the nomination.
    Errors:   see fleet.open_nomination; ValidationFailed for a bad id.
    Security: OWASP A01 - only this trade's own nominations are found.
    Scope:    SOW step 3; default Q-S4-A02-1
    """
    # The one named, if any.
    named = nomination_for(trade, body) if body.get("nomination") else None
    # It must be in play.
    return open_nomination(trade, named)


def keep_vessel(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command keepVessel: the contract also ships on the vessel that was substituted.
    Inputs:   trade; body {"nomination"}; _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition after Step 3 or when the vessel was not substituted; NotFound.
    Security: OWASP A01 - see nomination_for.
    Scope:    default Q-S4-A02-1
    """
    # Before approval only.
    not_done(trade)
    # Back in play beside the others.
    return keep(trade, nomination_for(trade, body))


def not_accept(nomination: VesselNomination, reason: str, user) -> None:
    """Purpose:  Record that a vessel is not accepted; the seller must nominate another.
    Inputs:   nomination - the nomination; reason - why; user - who decided.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who decided, when and why are kept.
    Scope:    BRD S3-W07, S3-A05
    """
    # Decision.
    nomination.status, nomination.decision_reason = VesselNomination.Status.REJECTED, reason[:REASON_MAX]
    # Who and when.
    nomination.decided_by, nomination.decided_at = user, timezone.now()
    # Save.
    nomination.save()
    # Its reading is closed as rejected.
    review.close(nomination.extraction, Extraction.Status.REJECTED, user)


def reject_vessel(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command rejectVessel: the vessel is not accepted. No email is sent.
    Inputs:   trade; body {"nomination", "reason"}; user - who decided.
    Output:   audit sentence.
    Errors:   ValidationFailed without a reason; InvalidTransition after Step 3 or when decided.
    Security: OWASP A09.
    Scope:    BRD S3-W07, S3-A05 (the user asks the seller outside the system; D17)
    """
    # Before approval only.
    not_done(trade)
    # Checked reason and the trade's own nomination.
    reason, nomination = reason_text(body["reason"]), nomination_for(trade, body)
    # Only a pending one.
    if nomination.status != VesselNomination.Status.PENDING:
        # Plain sentence.
        refuse("Only a pending nomination can be turned down.")
    # Record it.
    not_accept(nomination, reason, user)
    # Audit sentence.
    return f"Vessel {nomination.vessel_name} not accepted: {reason}"


def accept_port_change(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command acceptPortChange: take the new discharge port from a port change email.
    Inputs:   trade; body {"event"}; _user - unused.
    Output:   audit sentence with the earlier and the new port.
    Errors:   NotFound; InvalidTransition when already accepted or no port was read.
    Security: OWASP A09 - the earlier value stays in the history.
    Scope:    BRD S3-F06, S3-A06; default Q-S3-A06-2
    """
    # A port change of one of this trade's nominations.
    event = VesselEvent.objects.filter(
        pk=record_id(body, "event"), nomination__trade=trade, kind=VesselEvent.Kind.PORT_CHANGE
    ).first()
    # Missing, decided or empty.
    if event is None or event.accepted_at or not event.port:
        # Plain sentence.
        refuse("This port change cannot be accepted. It is not found, already accepted or names no port.")
    # Earlier port, then the new one.
    nomination, earlier = event.nomination, event.nomination.discharge_port
    # New port on the vessel record; its match in the port master is chosen again.
    nomination.discharge_port, nomination.port = event.port, None
    # A reason given for the earlier port does not cover the new one.
    nomination.acks.pop("port", None)
    # Save the record.
    nomination.save(update_fields=["discharge_port", "port", "acks", "updated_at"])
    # The change is decided.
    VesselEvent.objects.filter(pk=event.pk).update(accepted_at=timezone.now())
    # Audit sentence.
    return f"Discharge port changed from {earlier or 'not recorded'} to {event.port}"


def close_voyage(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command closeVoyage: a user closes the voyage of the approved vessel.
    Inputs:   trade; body {"reason"}; _user - unused.
    Output:   audit sentence.
    Errors:   ValidationFailed without a reason; InvalidTransition before approval or when closed.
    Security: OWASP A09.
    Scope:    BRD S3-A07; default Q-S3-A07-1 (the system never closes a voyage on its own)
    """
    # Checked reason and the vessel.
    reason, nomination = reason_text(body["reason"]), vessel_of(trade, body)
    # Only an approved vessel with an open voyage.
    if nomination.status != VesselNomination.Status.APPROVED or nomination.voyage_closed_at:
        # Plain sentence.
        refuse("Only the voyage of an approved vessel that is still open can be closed.")
    # Close it.
    VesselNomination.objects.filter(pk=nomination.pk).update(voyage_closed_at=timezone.now())
    # Audit sentence.
    return f"Closed the voyage of {nomination.vessel_name}: {reason}"


def register_commands() -> None:
    """Purpose:  Register the Step 3 commands with the command engine.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration (a wiring mistake).
    Security: OWASP A01 - every command needs the vessel area.
    Scope:    ADR-001
    """
    # Area of every Step 3 command.
    area = fixed_area(Area.VESSEL)
    # Link confirmation.
    register(Command("confirmNominationLink", area, confirm_link, ("nomination",), ("S3-F09",)))
    # Accepting lines.
    register(Command("ackCondition", area, ack_condition, ("rule", "reason"), ("S3-A05",)))
    # Vessel not accepted.
    register(Command("rejectVessel", area, reject_vessel, ("nomination", "reason"), ("S3-W07", "S3-A05")))
    # Port change.
    register(Command("acceptPortChange", area, accept_port_change, ("event",), ("S3-F06", "S3-A06")))
    # One contract on several vessels.
    register(Command("keepVessel", area, keep_vessel, ("nomination",), ("S3-A02", "S4-A02")))
    # Voyage closed.
    register(Command("closeVoyage", area, close_voyage, ("reason",), ("S3-A07",)))
