"""Module: trades / step lifecycle commands.
Registers the commands every step shares: approve, undo approval, reject, reopen, reassign and the
reminder. Each one only names the step engine function and the area it needs (ADR-001).
Scope: SOW steps 1-5 (confirm / approve / reject), BRD S1-A04, S2-A05, S3-A05, S4-A06, S5-A09
"""

from django.contrib.auth import get_user_model

from apps.core.engines.commands import Command, refuse, register
from apps.core.errors import NotFound
from apps.core.names import display_name
from apps.core.roles import Area, roles_of
from apps.trades import steps
from apps.trades.models import Trade

# Approval rows of every step.
APPROVAL_BRD = ("S1-A04", "S2-A05", "S3-A05", "S4-A06", "S5-A09")


def step_area(body: dict) -> Area:
    """Purpose:  The area a step command changes: the area of the step in the body.
    Inputs:   body - command body with "step".
    Output:   the area.
    Errors:   ValidationFailed for a bad step.
    Security: OWASP A01 - the role check uses the step's own area.
    Scope:    ADR-001
    """
    # Checked step, then its area.
    return steps.STEP_AREA[steps.step_of(body)]


def reassign(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command reassign: make another active user with a role the owner of the trade.
    Inputs:   trade; body {"owner": user name}; _user - unused.
    Output:   audit sentence.
    Errors:   NotFound when no active user with a role has that name.
    Security: OWASP A01 - only users who hold a role can own a trade.
    Scope:    SOW steps 1-5 (owner of the open step)
    """
    # Active user by user name.
    owner = get_user_model().objects.filter(username=str(body["owner"]), is_active=True).first()
    # Must exist and hold a role.
    if owner is None or not roles_of(owner):
        # Same answer for both.
        raise NotFound(code="USER_NOT_FOUND", message="This user was not found.")
    # New owner.
    trade.owner = owner
    # Save one column.
    trade.save(update_fields=["owner", "updated_at"])
    # Audit sentence.
    return f"Reassigned to {display_name(owner)}"


def remind(_trade: Trade, _body: dict, _user) -> str:
    """Purpose:  Command remindCounterparty: refused, because the system sends only RFQ and LC pack emails.
    Inputs:   unused.
    Output:   never returns.
    Errors:   InvalidTransition always.
    Security: nothing is sent outside Emami beyond D17.
    Scope:    D17; default Q-P-X20-1 (other emails are sent by hand)
    """
    # Plain sentence.
    refuse("Reminders are sent from Outlook. The system sends only RFQ and LC pack emails.")
    # Never reached.
    return ""


def current_area(body: dict) -> Area:
    """Purpose:  Area for commands about the whole trade: the Trade Confirmation area.
    Inputs:   body - unused.
    Output:   the area.
    Errors:   none.
    Security: OWASP A01 - only the Trade team may reassign trades or send reminders.
    Scope:    SOW steps 1-5
    """
    # Trade team owns trades.
    return Area.TRADE_CONFIRMATION


def register_lifecycle() -> None:
    """Purpose:  Register the shared step commands.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: none.
    Scope:    ADR-001
    """
    # Step moves.
    register(Command("approveStep", step_area, steps.approve, ("step",), APPROVAL_BRD))
    # Undo the latest approval.
    register(Command("undoApprove", step_area, steps.undo_approve, ("step",), APPROVAL_BRD))
    # Reject the open step.
    register(Command("rejectStep", step_area, steps.reject, ("step", "reason"), APPROVAL_BRD))
    # Reopen a done step.
    register(Command("reopenStep", step_area, steps.reopen, ("step", "reason"), APPROVAL_BRD))
    # Owner.
    register(Command("reassign", current_area, reassign, ("owner",)))
    # Reminder.
    register(Command("remindCounterparty", current_area, remind, ("email",)))
