"""Module: core / workflow engine.
Moves a business record from one status to the next. Each module declares its transitions as data
(a Workflow table); this engine checks the current status and the user's role, saves and audits.
Business rules never change a status field directly; they always call Workflow.apply.
Scope: SOW steps 1-6 (confirm, approve, reject and submit actions on every step)
"""

from dataclasses import dataclass

from django.db import transaction

from apps.core.audit import record_action
from apps.core.errors import InvalidTransition
from apps.core.roles import Area, require_change


@dataclass(frozen=True)
class Transition:
    """One allowed move: from which statuses, to which status, and which area's change right it needs."""

    # Statuses the record may be in before the move.
    from_statuses: frozenset[str]
    # Status after the move.
    to_status: str
    # Area whose change right the user needs.
    area: Area


@dataclass(frozen=True)
class Workflow:
    """The table of actions for one kind of record, for example the sales contract."""

    # Short name used in audit actions, for example CONTRACT.
    name: str
    # Action name to transition, for example "approve".
    transitions: dict[str, Transition]

    def transition_for(self, action: str, current_status: str) -> Transition:
        """Purpose:  Find the transition for an action from the record's current status.
        Inputs:   action - the action asked for; current_status - the record's status now.
        Output:   the matching transition.
        Errors:   InvalidTransition when the action is unknown or not allowed from this status.
        Security: OWASP A01 - a client cannot jump a record to any status it likes.
        Scope:    SOW steps 1-6
        """
        # Unknown actions are refused like disallowed ones.
        found = self.transitions.get(action)
        # The action must exist and start from the current status.
        if found is None or current_status not in found.from_statuses:
            # Stable code names the workflow and the action.
            raise InvalidTransition(
                code=f"{self.name}_{action.upper()}_NOT_ALLOWED",
                message=f"This record cannot be moved with '{action}' while it is '{current_status}'.",
            )
        # The move is allowed from here.
        return found

    def apply(self, record, action: str, user, note: str = ""):
        """Purpose:  Move a record to its next status for one action, after the checks.
        Inputs:   record - model with a "status" field; action - action name; user - who acts;
                  note - short audit note.
        Output:   the saved record.
        Errors:   AccessDenied for a missing role; InvalidTransition for a disallowed move.
        Security: OWASP A01 role check and A09 audit entry, in one transaction.
        Scope:    SOW steps 1-6
        """
        # Check the move first, then the role for its area.
        move = self.transition_for(action, record.status)
        # Role check uses the single rule source.
        require_change(user, move.area)
        # Status change and audit row succeed or fail together.
        with transaction.atomic():
            # New status.
            record.status = move.to_status
            # Save only the status column.
            record.save(update_fields=["status"])
            # Audit row, for example CONTRACT_APPROVE.
            record_action(user, f"{self.name}_{action.upper()}", record, note)
        # Caller gets the updated record.
        return record
