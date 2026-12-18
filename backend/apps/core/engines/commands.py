"""Module: core / command engine.
One registry and one dispatcher for every command a user sends about a record (ADR-001).
A step module registers each command once: its name, the role area it needs, the body keys it
requires, its handler and the BRD rows it implements. The dispatcher validates the body, checks the
role, runs the handler in one transaction and writes the audit row. No step repeats these checks.
Scope: SOW steps 1-6 (every user action), BRD rows listed per command
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.db import transaction

from apps.core.audit import Change, record_action
from apps.core.errors import InvalidTransition, ValidationFailed
from apps.core.roles import Area, require_change


@dataclass(frozen=True)
class Command:
    """One command a user may send, with everything the dispatcher needs to run it safely."""

    # Command name as the frontend sends it, for example "approveStep".
    name: str
    # Gives the role area the command changes, from the request body.
    area_of: Callable[[dict], Area]
    # Runs the change; returns the plain sentence written to the audit log.
    handler: Callable[[object, dict, object], str]
    # Body keys that must be present.
    required: tuple[str, ...] = ()
    # BRD rows this command implements, for traceability.
    brd: tuple[str, ...] = ()


# Every registered command by name.
REGISTRY: dict[str, Command] = {}


def register(command: Command) -> None:
    """Purpose:  Add one command to the registry at start-up.
    Inputs:   command - the command to add.
    Output:   none.
    Errors:   ValueError when the same name is registered twice (a wiring mistake).
    Security: none.
    Scope:    ADR-001
    """
    # Two handlers for one name would hide one of them.
    if command.name in REGISTRY:
        # Fail at start-up, never at request time.
        raise ValueError(f"command registered twice: {command.name}")
    # Keep it.
    REGISTRY[command.name] = command


def fixed_area(area: Area) -> Callable[[dict], Area]:
    """Purpose:  Make an area resolver for a command that always changes the same area.
    Inputs:   area - the area.
    Output:   a function that ignores the body and returns the area.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # The body does not matter.
    return lambda _body: area


def command_for(body: dict) -> Command:
    """Purpose:  Find the registered command for a request body and check its required keys.
    Inputs:   body - the parsed JSON body.
    Output:   the command.
    Errors:   ValidationFailed for an unknown type or a missing key.
    Security: OWASP A03 and A08 - only registered commands with their required keys are run.
    Scope:    ADR-001
    """
    # Unknown or missing types are refused alike.
    command = REGISTRY.get(str(body.get("type", "")))
    # No such command.
    if command is None:
        # Plain message for the screen.
        raise ValidationFailed(code="COMMAND_UNKNOWN", message="This action is not known.")
    # Keys the command needs but the body lacks.
    missing = [key for key in command.required if key not in body]
    # Refuse an incomplete body.
    if missing:
        # Name the missing values.
        raise ValidationFailed(code="COMMAND_INCOMPLETE", message=f"Missing value: {', '.join(missing)}.")
    # Ready to run.
    return command


def dispatch(record, body: dict, user) -> str | Change:
    """Purpose:  Run one command on one record: role check, handler, audit, in one transaction.
    Inputs:   record - the record the command is about (a trade); body - the request body;
              user - who sends it.
    Output:   the audit sentence, or the Change, the handler returned.
    Errors:   ValidationFailed, AccessDenied, InvalidTransition or NotFound from the checks and
              the handler; nothing is saved when any is raised.
    Security: OWASP A01 role check before any change; A09 audit row with every change.
    Scope:    ADR-001; SOW steps 1-6
    """
    # Find and validate the command.
    command = command_for(body)
    # Role check for the area the command changes.
    require_change(user, command.area_of(body))
    # Change and audit succeed or fail together.
    with transaction.atomic():
        # Run the step's handler.
        sentence = command.handler(record, body, user)
        # Audit row named after the command.
        record_action(user, f"CMD_{command.name}"[:64], record, sentence)
    # Caller rebuilds the record view.
    return sentence


def refuse(message: str, code: str = "ACTION_NOT_ALLOWED") -> None:
    """Purpose:  Stop a command because the record's state does not allow it.
    Inputs:   message - plain sentence for the screen; code - stable code.
    Output:   none.
    Errors:   InvalidTransition (409) always.
    Security: none.
    Scope:    ADR-001
    """
    # One way to say "not now" for every step.
    raise InvalidTransition(code=code, message=message)
