"""Module: trades / revised TC or contract.
A TC or contract that arrives again with different values for a live trade never replaces the
current one on its own. It is held as the trade's pending revision until a user accepts it (the new
reading replaces the old one and the trade goes back to the step that reviews it, with every later
step reopened) or rejects it with a reason. Several can wait; each has its own decision, the oldest
first, so no revision is ever lost.
Scope: BRD S1-A01, S2-D02; defaults Q1 and Q5 in docs/OPEN_QUESTIONS.md
"""

from apps.core.audit import record_action
from apps.core.engines.commands import Command, fixed_area, refuse, register
from apps.core.errors import ValidationFailed
from apps.core.roles import Area, require_change
from apps.extraction.models import Extraction
from apps.extraction.routing import link_email
from apps.trades import steps
from apps.trades.models import ReviewStatus, SalesContract, Trade
from apps.trades.revision_changes import changes_between

# Step that reviews each kind, and the area whose change right is needed.
KINDS = {"tc": (1, Area.TRADE_CONFIRMATION), "contract": (2, Area.SALES_CONTRACT)}
# Key of the held revisions in Trade.step_notes, oldest first.
NOTE_KEY = "revisions"
# Longest reason kept.
REASON_MAX = 300
# Hooks a step adds to run after its document is replaced, by kind.
REFRESH: dict[str, list] = {}


def hold(trade: Trade, kind: str, reading: Extraction) -> None:
    """Purpose:  Hold a new reading as the trade's pending revision.
    Inputs:   trade; kind - "tc" or "contract"; reading - the new reading.
    Output:   none.
    Errors:   none.
    Security: none; nothing on the trade changes until a user decides.
    Scope:    defaults Q1, Q5
    """
    # Email it came in, if any.
    email = reading.email
    # Fresh, locked copy of the notes, so a user's command in progress cannot overwrite the note.
    trade.step_notes = Trade.objects.select_for_update().values_list("step_notes", flat=True).get(pk=trade.pk)
    # Added after the ones already waiting.
    trade.step_notes[NOTE_KEY] = [
        *held_of(trade),
        {
            "kind": kind,
            "reading": reading.pk,
            "mailId": f"in-{email.pk}" if email else None,
            "receivedAt": email.received_at.isoformat() if email else reading.created_at.isoformat(),
        },
    ]
    # Save the notes.
    trade.save(update_fields=["step_notes"])
    # The revised document belongs to this trade.
    link_email(reading, trade)
    # History shows the revision arrived.
    record_action(None, f"{kind.upper()}_REVISION", trade, f"Reading {reading.pk} held for a decision")


def held_of(trade: Trade) -> list[dict]:
    """Purpose:  The revisions waiting on a trade, oldest first.
    Inputs:   trade.
    Output:   the stored notes; empty when nothing waits.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Stored list.
    return trade.step_notes.get(NOTE_KEY) or []


def release(trade: Trade, reading_id: int) -> bool:
    """Purpose:  Take one reading off the trade's waiting revisions.
    Inputs:   trade; reading_id - the held reading.
    Output:   True when it was waiting.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q3, Q5
    """
    # What waits now.
    held = held_of(trade)
    # The others stay.
    trade.step_notes[NOTE_KEY] = [note for note in held if note["reading"] != reading_id]
    # Save the notes.
    trade.save(update_fields=["step_notes"])
    # Was it there?
    return len(held) != len(trade.step_notes[NOTE_KEY])


def holder_of(reading: Extraction) -> Trade | None:
    """Purpose:  The trade a reading waits on as a revision.
    Inputs:   reading - the reading.
    Output:   the trade, or None.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q3, Q5
    """
    # The trade its email or file is linked to.
    trade = getattr(reading.email or reading.attachment, "trade", None)
    # Only when the reading waits there.
    waits = trade is not None and any(note["reading"] == reading.pk for note in held_of(trade))
    # Trade or None.
    return trade if waits else None


def pending_of(trade: Trade) -> dict | None:
    """Purpose:  The trade's oldest waiting revision in the screen shape.
    Inputs:   trade.
    Output:   {"kind", "mailId", "receivedAt", "reading", "waiting", "changes"} or None; waiting counts
              every held revision; changes lists every field whose held value differs from the
              current one as {"key", "label", "from", "to"}.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Waiting revisions.
    held = held_of(trade)
    # Nothing waits.
    if not held:
        # No revision.
        return None
    # Oldest first.
    note = held[0]
    # What the held reading changes against the current reading of the same document.
    changes = changes_between(current_reading_id(trade, note["kind"]), note["reading"])
    # Screen shape.
    return note | {"waiting": len(held), "changes": changes}


def current_reading_id(trade: Trade, kind: str) -> int | None:
    """Purpose:  The id of the reading the trade uses now for a TC or a contract.
    Inputs:   trade; kind - "tc" or "contract".
    Output:   the reading id, or None when the trade has no such document.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # The record that holds the reading.
    record = getattr(trade, "confirmation", None) if kind == "tc" else contract_record(trade)
    # Its reading, if any.
    return record.extraction_id if record else None


def reason_of(body: dict) -> str:
    """Purpose:  The reason of a decideRevision command.
    Inputs:   body - the command body.
    Output:   the reason, trimmed.
    Errors:   ValidationFailed when it is empty.
    Security: OWASP A03 - length capped.
    Scope:    defaults Q1, Q5
    """
    # Trimmed and capped.
    reason = str(body.get("reason") or "").strip()[:REASON_MAX]
    # Required both ways.
    if not reason:
        # Plain message.
        raise ValidationFailed(code="REASON_REQUIRED", message="Give a reason.")
    # Checked.
    return reason


def replace_reading(trade: Trade, kind: str, reading: Extraction) -> None:
    """Purpose:  Make the new reading the one the step reviews.
    Inputs:   trade; kind - "tc" or "contract"; reading - the new reading.
    Output:   none.
    Errors:   NotFound-style refusal when the record is gone.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # The record that holds the reading.
    record = getattr(trade, "confirmation", None) if kind == "tc" else contract_record(trade)
    # Nothing to replace.
    if record is None:
        # Plain sentence.
        refuse("The document this revision replaces is no longer there.", code="REVISION_STALE")
    # New reading; a rejected document is replaced by one that waits for review.
    record.extraction, record.status = reading, ReviewStatus.PENDING
    # Save both.
    record.save(update_fields=["extraction", "status", "updated_at"])


def contract_record(trade: Trade) -> SalesContract | None:
    """Purpose:  The trade's current contract record.
    Inputs:   trade.
    Output:   the newest contract, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q5
    """
    # Newest first.
    return SalesContract.objects.filter(trade=trade).order_by("-created_at", "-pk").first()


def decide_revision(trade: Trade, body: dict, user) -> str:
    """Purpose:  Command decideRevision: accept or reject the pending revision.
    Inputs:   trade; body {"accept", "reason"}; user - who decides.
    Output:   the audit sentence.
    Errors:   InvalidTransition when nothing is pending; ValidationFailed without a reason;
              AccessDenied without the change right of the reviewing step.
    Security: OWASP A01 - the change right of the step the revision belongs to.
    Scope:    defaults Q1, Q5
    """
    # The note this decision is about, and the reason.
    note, reason = note_for(trade, body.get("reading")), reason_of(body)
    # Step and area of this kind.
    step, area = KINDS[note["kind"]]
    # Right of that step.
    require_change(user, area)
    # Note is used up either way.
    release(trade, note["reading"])
    # Rejected: only the history changes.
    if body.get("accept") is not True:
        # Audit sentence.
        return f"Rejected the revised {note['kind']}: {reason}"
    # Accepted: new reading and back to its step.
    accept(trade, note, step, user)
    # Audit sentence.
    return f"Accepted the revised {note['kind']}: {reason}"


def note_for(trade: Trade, reading_id) -> dict:
    """Purpose:  The waiting revision a decision is about.
    Inputs:   trade; reading_id - the "reading" the screen showed, or None for the oldest.
    Output:   the stored note.
    Errors:   InvalidTransition when nothing waits, or the one shown is already decided.
    Security: OWASP A04 - a decision never lands on a revision the user did not see.
    Scope:    defaults Q1, Q5
    """
    # The one shown, else the oldest.
    wanted = [note for note in held_of(trade) if reading_id in (None, note["reading"])]
    # Something must wait.
    if not wanted:
        # Plain sentence.
        refuse("No revised document is waiting for a decision.", code="NO_REVISION")
    # The note.
    return wanted[0]


def accept(trade: Trade, note: dict, step: int, user) -> None:
    """Purpose:  Use the revised reading and reopen its step and every later one.
    Inputs:   trade; note - the pending note; step - the reviewing step; user - who accepts.
    Output:   none.
    Errors:   see replace_reading.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Stored reading.
    reading = Extraction.objects.get(pk=note["reading"])
    # Replace it.
    replace_reading(trade, note["kind"], reading)
    # Back to the step when the trade has reached it; a trade before it only gets the new reading.
    if step <= steps.current_step(trade):
        # Later steps undo their effects.
        steps.undo_from(trade, step, user)
    # The step's own refresh, for example the contract comparison runs again.
    for hook in REFRESH.get(note["kind"], []):
        # One hook.
        hook(trade)
    # Save notes and stage.
    trade.save()


def register_revision() -> None:
    """Purpose:  Register the decideRevision command.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: the handler checks the right of the step the revision belongs to.
    Scope:    ADR-001
    """
    # Shared with Step 1 rights for the role check before the handler.
    register(
        Command(
            "decideRevision",
            fixed_area(Area.TRADE_CONFIRMATION),
            decide_revision,
            ("accept", "reason"),
            ("S2-D02",),
        )
    )
