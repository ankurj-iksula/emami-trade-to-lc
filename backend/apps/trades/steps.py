"""Module: trades / step workflow engine.
The one place that moves a trade through steps 1 to 5: approve, reject, reopen and undo (ADR-001).
Each step module registers its readiness check (the reasons it cannot be approved yet) and its
hooks (what happens on approval, rejection or reopening). The engine itself holds no step rules.
Scope: SOW steps 1-5 (confirm / approve / reject on every step); BRD S1-A04, S2-A05, S3-A05, S4-A06, S5-A09
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from apps.core.audit import trade_history
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.core.roles import Area
from apps.trades.models import SalesContract, Stage, Trade

# Stage a trade is in while each step is open.
STEP_STAGE = {1: Stage.CONFIRMATION, 2: Stage.CONTRACT, 3: Stage.VESSEL, 4: Stage.FINANCING, 5: Stage.LC}
# Step number of each stage; a completed trade is past step 5.
STAGE_STEP = {**{stage: step for step, stage in STEP_STAGE.items()}, Stage.COMPLETED: 6}
# Role area each step changes.
STEP_AREA = {
    1: Area.TRADE_CONFIRMATION,
    2: Area.SALES_CONTRACT,
    3: Area.VESSEL,
    4: Area.FINANCING,
    5: Area.LC,
}
# Step whose document each revision kind replaces (apps/trades/revision.py).
REVISION_STEP = {"tc": 1, "contract": 2}
# Plain step names for messages.
STEP_NAMES = {
    1: "Trade confirmation",
    2: "Sales contract",
    3: "Vessel and compliance",
    4: "Financing",
    5: "LC application",
}


@dataclass
class StepRules:
    """What one step module tells the engine about its step."""

    # Returns the reasons the step cannot be approved yet; empty means ready.
    ready: Callable[[Trade], list[str]] = lambda _trade: []
    # Called after approval, inside the same transaction.
    on_approved: list[Callable[[Trade, object], None]] = field(default_factory=list)
    # Called on rejection with the reason; None means the step cannot be rejected.
    on_rejected: Callable[[Trade, str, object], None] | None = None
    # Called when the trade is reopened at or before this step, to undo the step's later effects.
    on_reopened: list[Callable[[Trade, object], None]] = field(default_factory=list)


# Rules per step number, filled by the step modules at start-up.
RULES: dict[int, StepRules] = {step: StepRules() for step in STEP_STAGE}


def step_of(body: dict) -> int:
    """Purpose:  Read and check the step number in a command body.
    Inputs:   body - the command body.
    Output:   the step number, 1 to 5.
    Errors:   ValidationFailed when the step is missing or not 1 to 5.
    Security: OWASP A03 - the step is checked before it selects any rule or area.
    Scope:    ADR-001
    """
    # Only whole numbers 1 to 5 name a step.
    step = body.get("step")
    # Booleans are ints in Python; refuse them too.
    if not isinstance(step, int) or isinstance(step, bool) or step not in STEP_STAGE:
        # Plain message for the screen.
        raise ValidationFailed(code="STEP_INVALID", message="Choose a step from 1 to 5.")
    # A valid step.
    return step


def current_step(trade: Trade) -> int:
    """Purpose:  Give the step that is open on a trade (6 when all steps are done).
    Inputs:   trade - the trade.
    Output:   the step number.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # Stage maps one to one to a step.
    return STAGE_STEP[trade.stage]


def is_contract_only(trade: Trade) -> bool:
    """Purpose:  Say whether a trade started from a contract, with no trade confirmation.
    Inputs:   trade.
    Output:   True when its contract has no TC to compare with.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01, S2-A03
    """
    # Source of its contract, if it has one.
    return getattr(getattr(trade, "contract", None), "source", "") == SalesContract.Source.MANUAL


def status_of(trade: Trade) -> dict[int, str]:
    """Purpose:  Give the state of every step for the screens: done, active, waiting or skipped.
    Inputs:   trade - the trade.
    Output:   step number to state.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5 (stage-wise trade view)
    """
    # The open step.
    now = current_step(trade)
    # Before the open step is done, after it is waiting.
    states = {step: "done" if step < now else "active" if step == now else "waiting" for step in STEP_STAGE}
    # With no trade confirmation nobody confirmed step 1.
    return states | ({1: "skipped"} if is_contract_only(trade) else {})


def move_to(trade: Trade, step: int) -> None:
    """Purpose:  Put the trade on a step (6 means completed) and save.
    Inputs:   trade - the trade; step - 1 to 6.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # Step 6 is the completed stage.
    trade.stage = STEP_STAGE.get(step, Stage.COMPLETED)
    # Save the stage and the notes together.
    trade.save(update_fields=["stage", "step_notes", "updated_at"])


def must_be_open(trade: Trade, step: int) -> None:
    """Purpose:  Stop a command for a step that is not the open step.
    Inputs:   trade - the trade; step - the step the command is about.
    Output:   none.
    Errors:   InvalidTransition (409) when the step is not open.
    Security: OWASP A01 - a client cannot act on a closed or future step.
    Scope:    ADR-001
    """
    # Only the open step accepts changes.
    if current_step(trade) != step:
        # Plain sentence for the screen.
        refuse(f"{STEP_NAMES[step]} is not open.", code="STEP_NOT_OPEN")


def no_waiting_revision(trade: Trade, step: int) -> None:
    """Purpose:  Refuse to approve a step while a revised TC or contract for it, or an earlier step, waits.
    Inputs:   trade - the trade; step - the step to approve.
    Output:   none.
    Errors:   InvalidTransition (409) with a plain sentence.
    Security: OWASP A04 - the server enforces what the screen shows; nothing is approved over a revision.
    Scope:    defaults Q1, Q5
    """
    # Steps of the waiting revisions: a TC belongs to Step 1, a contract to Step 2.
    owners = [REVISION_STEP[note["kind"]] for note in trade.step_notes.get("revisions") or []]
    # Each blocks its own step and every later one.
    if any(owner <= step for owner in owners):
        # Plain sentence.
        refuse("Accept or reject the revised document first.", code="REVISION_PENDING")


def approve(trade: Trade, body: dict, user) -> str:
    """Purpose:  Approve the open step after its readiness check, and open the next step.
    Inputs:   trade - the trade; body - {step, note}; user - who approves.
    Output:   the audit sentence.
    Errors:   InvalidTransition (409) listing what is still open.
    Security: OWASP A01 - the state is checked on the server, never trusted from the screen.
    Scope:    BRD S1-A04, S2-A05, S3-A05, S4-A06, S5-A09
    """
    # Step from the body, checked.
    step = step_of(body)
    # Only the open step can be approved, and not while its document has a revision waiting.
    must_be_open(trade, step)
    # A waiting revision of this step or an earlier one decides first.
    no_waiting_revision(trade, step)
    # Reasons from the step module.
    reasons = RULES[step].ready(trade)
    # Anything open blocks approval.
    if reasons:
        # All reasons in one sentence.
        refuse(" ".join(reasons), code="STEP_NOT_READY")
    # Keep the approval note for the step.
    trade.step_notes[str(step)] = str(body.get("note", ""))[:300]
    # Open the next step.
    move_to(trade, step + 1)
    # Step effects, in the same transaction.
    for hook in RULES[step].on_approved:
        # For example: create the financing request.
        hook(trade, user)
    # Audit sentence.
    return f"Approved {STEP_NAMES[step].lower()}"


def reason_of(body: dict) -> str:
    """Purpose:  Read the reason a reject or reopen needs.
    Inputs:   body - the command body.
    Output:   the reason text.
    Errors:   ValidationFailed when the reason is empty.
    Security: OWASP A09 - every reversal carries a reason in the audit log.
    Scope:    BRD S1-A04, S2-A05, S3-A05
    """
    # Trimmed and cut to the audit column size.
    reason = str(body.get("reason", "")).strip()[:300]
    # Empty reasons are refused.
    if not reason:
        # Plain message for the screen.
        raise ValidationFailed(code="REASON_REQUIRED", message="Give a reason.")
    # The reason.
    return reason


def reject(trade: Trade, body: dict, user) -> str:
    """Purpose:  Reject the document of the open step, through the step's own rejection hook.
    Inputs:   trade - the trade; body - {step, reason}; user - who rejects.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the step cannot be rejected; ValidationFailed without a reason.
    Security: OWASP A01 and A09.
    Scope:    BRD S1-A04, S2-A05, S3-A05
    """
    # Step and reason from the body.
    step, reason = step_of(body), reason_of(body)
    # Only the open step.
    must_be_open(trade, step)
    # Steps without a rejection hook cannot be rejected.
    hook = RULES[step].on_rejected
    # Refuse plainly.
    if hook is None:
        # Plain sentence.
        refuse(f"{STEP_NAMES[step]} cannot be rejected. Reopen an earlier step instead.")
    # The step module decides what rejection means.
    hook(trade, reason, user)
    # Audit sentence.
    return f"Rejected {STEP_NAMES[step].lower()}: {reason}"


def reopen(trade: Trade, body: dict, user) -> str:
    """Purpose:  Reopen a completed step; every later step closes again.
    Inputs:   trade - the trade; body - {step, reason}; user - who reopens.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the step is not done yet; ValidationFailed without a reason.
    Security: OWASP A09 - the reason is kept.
    Scope:    BRD S2-A05 (revised documents), S4-A06 (treasury edits before approval)
    """
    # Step and reason from the body.
    step, reason = step_of(body), reason_of(body)
    # Only a done step can be reopened.
    if step >= current_step(trade):
        # Plain sentence.
        refuse(f"{STEP_NAMES[step]} is not done yet.", code="STEP_NOT_DONE")
    # Undo later effects, latest step first.
    undo_from(trade, step, user)
    # Audit sentence.
    return f"Reopened {STEP_NAMES[step].lower()}: {reason}"


def undo_from(trade: Trade, step: int, user) -> None:
    """Purpose:  Put the trade back on a step and let every step from there undo its effects.
    Inputs:   trade - the trade; step - the step to reopen; user - who acts.
    Output:   none.
    Errors:   none of its own.
    Security: none.
    Scope:    ADR-001
    """
    # Later steps first, so dependants go before what they depend on.
    for later in sorted((s for s in STEP_STAGE if s >= step), reverse=True):
        # Each step's own undo hooks.
        for hook in RULES[later].on_reopened:
            # For example: unlock the allocation.
            hook(trade, user)
        # Notes of reopened steps no longer apply.
        trade.step_notes.pop(str(later), None)
    # Back to the step.
    move_to(trade, step)


def undo_approve(trade: Trade, body: dict, user) -> str:
    """Purpose:  Undo the last approval when nothing has happened on the trade since.
    Inputs:   trade - the trade; body - {step}; user - who undoes.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the approval is not the trade's last action.
    Security: OWASP A09 - the undo is audited like any change.
    Scope:    ADR-001 (frontend Undo on the approval message); see docs/OPEN_QUESTIONS.md
    """
    # Step from the body.
    step = step_of(body)
    # The trade's last audited command.
    last = trade_history(trade.pk).filter(action__startswith="CMD_").order_by("-created_at", "-pk").first()
    # Only the latest action, and only an approval of this step, can be undone.
    if step != current_step(trade) - 1 or last is None or last.action != "CMD_approveStep":
        # Plain sentence.
        refuse("This approval can no longer be undone. Reopen the step instead.", code="UNDO_TOO_LATE")
    # Same as reopening, with a fixed reason.
    undo_from(trade, step, user)
    # Audit sentence.
    return f"Undid approval of {STEP_NAMES[step].lower()}"
