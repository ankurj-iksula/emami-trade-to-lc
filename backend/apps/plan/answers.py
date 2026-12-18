"""Module: plan / answering the questions of a new version.
Scope: decision D31
"""

from apps.core.api import get_or_404
from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.roles import Area, require_change
from apps.core.values import record_id
from apps.plan import hooks
from apps.plan.compare import AT_BANK
from apps.plan.edit import from_plan, remove_line
from apps.plan.fields import FIELDS
from apps.plan.lines import line_named, must_be_unlocked
from apps.plan.models import LCLine, PlanChange


def answer_missing(change: PlanChange, line: LCLine, yes: bool, user) -> tuple[str, str]:
    """Purpose:  Remove or keep a line that is not in the new plan.
    Inputs:   change - the question; line - its line; yes - remove it; user - who.
    Output:   (result, reason).
    Errors:   InvalidTransition when the line is locked.
    Security: the line stays in the history.
    Scope:    decision D31
    """
    # Remove.
    if yes:
        # With its quote and draft.
        remove_line(line, user)
        # Result.
        return "Line removed", ""
    # Kept by hand: later versions do not ask again.
    line.version = None
    # Saved.
    line.save(update_fields=["version", "updated_at"])
    # Result.
    return "Kept", ""


def answer_value(change: PlanChange, line: LCLine, yes: bool, user) -> tuple[str, str]:
    """Purpose:  Use or refuse a value of the new plan.
    Inputs:   change; line; yes - use it; user.
    Output:   (result, why).
    Errors:   InvalidTransition for a value that could not be read.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Refused.
    if not yes:
        # Not asked again for the same text.
        line.plan_values[change.key] = change.value["text"]
        # Stored.
        line.save(update_fields=["plan_values", "updated_at"])
        # The line stays as it is.
        return "Kept", ""
    # Nothing to use.
    if change.value["value"] is None:
        # Plain message.
        refuse("This value could not be read. Change it on the LC line.", code="PLAN_NO_VALUE")
    # The trade it is on now.
    left = line.trade
    # Used.
    why = from_plan(line, change.key, change.value, user)
    # Draft, quote and steps.
    hooks.run_settled(line, user, left)
    # Done.
    return "Applied", why


def answer_change(body: dict, user) -> str:
    """Purpose:  Action answerChange: decide on one question of the plan.
    Inputs:   body - {change, yes}; user.
    Output:   sentence for the user.
    Errors:   NotFound, AccessDenied; InvalidTransition when it is answered or the line is locked.
    Security: OWASP A01 - only finance decides on an LC date.
    Scope:    decision D31; BRD S4-A02
    """
    # The question.
    change = get_or_404(PlanChange.objects.all(), record_id(body["change"]))
    # Answered already.
    if change.result:
        # Plain message.
        refuse("This question is already answered.", code="PLAN_ANSWERED")
    # The date comes from finance.
    if change.key == "date":
        # Their right.
        require_change(user, Area.GO_AHEAD)
    # Its line.
    line = line_named(change.line_id)
    # Not at the bank.
    must_be_unlocked(line)
    # A value or the whole line.
    answer = answer_value if change.key else answer_missing
    # Done.
    change.result, change.why = answer(change, line, body["yes"] is True, user)
    # Who decided.
    change.why, change.answered_by = change.why[:300], user
    # Stored.
    change.save(update_fields=["result", "why", "answered_by", "updated_at"])
    # What it was about.
    about = FIELDS[change.key].label if change.key else "line"
    # History.
    record_action(user, "PLAN_ANSWER", line, f"{line}, {about}: {change.result}")
    # For the user.
    return f"{line}: {change.result}. {change.why}".strip()


def close_for_bank(line: LCLine) -> None:
    """Purpose:  Close the open questions of a line that the bank has now.
    Inputs:   line.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Nobody can answer them any more.
    PlanChange.objects.filter(line=line, result="").exclude(question="").update(
        result="Not updated", why=AT_BANK
    )
