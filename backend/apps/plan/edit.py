"""Module: plan / changing an LC line, by a user or by a new version of the plan.
Scope: decision D32; BRD S4-A02, S4-A07
"""

from apps.core.audit import Change, record_action
from apps.core.errors import ValidationFailed
from apps.core.names import display_name
from apps.core.roles import Area, require_change
from apps.plan import hooks
from apps.plan.fields import FIELDS, SCREEN_KEYS, WRITTEN
from apps.plan.lines import must_be_unlocked
from apps.plan.models import LCLine, PlanChange


def store_values(line: LCLine, changes: dict) -> list[tuple[str, str, str]]:
    """Purpose:  Put new values on a line, not saved yet.
    Inputs:   line - the line; changes - key to value.
    Output:   (key, old text, new text) of each value that really changed.
    Errors:   ValidationFailed, NotFound from the setters.
    Security: see setters.
    Scope:    decision D32
    """
    # What changed.
    done = []
    # In the fixed order, because the trade decides supplier and vessel.
    for key in (key for key in FIELDS if key in changes):
        # As shown before.
        old = FIELDS[key].show(line)
        # Checked and stored.
        FIELDS[key].store(line, changes[key])
        # As shown now.
        new = FIELDS[key].show(line)
        # Only real changes count.
        if new != old:
            # For the history.
            done.append((key, old, new))
    # All changes.
    return done


def save_changes(line: LCLine, done: list[tuple[str, str, str]], user) -> list[str]:
    """Purpose:  Save changed values, remove what they made out of date and write the history.
    Inputs:   line - the line; done - (key, old, new) of each change; user - who, or None for the plan.
    Output:   sentences about what was removed.
    Errors:   none.
    Security: every change is audited with its old and new value.
    Scope:    decision D32
    """
    # What the changes mean for the quote and the LC.
    effects = effects_of(done)
    # Finance is asked again with the new values.
    line.quote_asked_at = None if effects else line.quote_asked_at
    # The line.
    line.save()
    # Quote, go-ahead, draft and documents.
    removed = hooks.run_resets(line, effects, user)
    # One history entry for each value.
    for key, old, new in done:
        # Old and new.
        label = FIELDS[key].label
        # With the value names.
        record_action(user, "LINE_CHANGED", line, Change(f"{line}: changed {label}", label, old, new))
    # What went with it.
    for sentence in removed:
        # One entry each.
        record_action(user, "LINE_RESET", line, f"{line}: {sentence}")
    # For the change list.
    return removed


def effects_of(done: list[tuple[str, str, str]]) -> set:
    """Purpose:  What changed values undo.
    Inputs:   done - (key, old, new) of each change.
    Output:   effects.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Those that undo something.
    return {FIELDS[key].effect for key, _old, _new in done} - {None}


def check_keys(changes, user) -> None:
    """Purpose:  Check which values a user wants to change.
    Inputs:   changes - new value by field key, as sent; user.
    Output:   none.
    Errors:   ValidationFailed for unknown keys; AccessDenied.
    Security: OWASP A01 - only finance changes the LC date.
    Scope:    decisions D31, D32
    """
    # Known keys only.
    if not isinstance(changes, dict) or not changes or changes.keys() - SCREEN_KEYS:
        # Plain message.
        raise ValidationFailed(code="LINE_CHANGES_INVALID", message="Send the values of the line to change.")
    # The date comes from finance.
    if "date" in changes:
        # Their right.
        require_change(user, Area.GO_AHEAD)


def close_questions(line: LCLine, keys: set[str], user) -> None:
    """Purpose:  Close the questions of the plan about values a user has just set.
    Inputs:   line - the line; keys - the changed keys; user - who.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Still open ones.
    waiting = PlanChange.objects.filter(line=line, key__in=keys, result="")
    # The plan's value is known from now on, so it is not asked again.
    for change in waiting:
        # Its text in the file.
        line.plan_values[change.key] = change.value["text"]
    # Answered by hand.
    waiting.update(result="Changed by hand", answered_by=user)


def change_line(line: LCLine, changes: dict, user, confirmed: bool = False) -> str:
    """Purpose:  Action changeLine: change values of a line that the bank does not have yet.
    Inputs:   line; changes - new value by field key; user; confirmed - the user saw what differs for the
              approved quote.
    Output:   sentence for the user.
    Errors:   ValidationFailed, NotFound, AccessDenied; InvalidTransition for a locked line or when the user
              must confirm first.
    Security: OWASP A01 - the lock is checked on the server.
    Scope:    decisions D32, D42; BRD S4-A02
    """
    # Allowed.
    check_keys(changes, user)
    # Not at the bank.
    must_be_unlocked(line)
    # The trade it is on now.
    left = line.trade
    # New values, not saved yet.
    done = store_values(line, changes)
    # Questions first.
    hooks.run_confirms(line, effects_of(done), confirmed, user)
    # Who set them.
    line.touched |= {key: display_name(user) for key, _old, _new in done}
    # The last one.
    line.changed_by = display_name(user)[:120] if done else line.changed_by
    # Questions of the plan about them.
    close_questions(line, set(changes), user)
    # Saved.
    removed = save_changes(line, done, user)
    # Draft, quote and steps.
    hooks.run_settled(line, user, left)
    # What happened.
    return " ".join([f"{line} changed." if done else f"{line} is unchanged.", *removed])


def remove_line(line: LCLine, user) -> None:
    """Purpose:  Take a line out of the plan; it stays in the history.
    Inputs:   line - the line; user - who.
    Output:   none.
    Errors:   InvalidTransition when locked.
    Security: nothing is deleted.
    Scope:    decision D31
    """
    # A line at the bank stays.
    must_be_unlocked(line)
    # Off the screens.
    line.removed = True
    # Saved.
    line.save()
    # Its quote and draft go too.
    hooks.run_resets(line, {hooks.Effect.MOVED}, user)
    # History.
    record_action(user, "LINE_REMOVED", line, f"Removed {line}: it is not in the new LC plan")
    # Its trade now has one line less.
    hooks.run_trades(line.trade, user)


def vessel_from_plan(line: LCLine, text: str) -> list[tuple[str, str, str]]:
    """Purpose:  Put the vessel name of the plan on a line, not saved yet.
    Inputs:   line - an open line; text - the name in the plan.
    Output:   [("vessel", old, new)], or [] when the line shows the same vessel as before.
    Errors:   none; on a linked line the vessel stays one of the trade's, and the plan's name picks it.
    Security: none.
    Scope:    decision D31
    """
    # Shown before.
    old = FIELDS["vessel"].show(line)
    # A vessel chosen before no longer counts.
    line.nomination, line.vessel_text = None, text[:120]
    # Shown now.
    new = FIELDS["vessel"].show(line)
    # Only a real change.
    return [("vessel", old, new)] if new != old else []


def from_plan(line: LCLine, key: str, cell: dict, user) -> str:
    """Purpose:  Put one value of the plan on a line.
    Inputs:   line - an open line; key - the value's key; cell - {"value", "text"}; user - who, or None.
    Output:   sentences about what was removed.
    Errors:   none for values the reader made.
    Security: none.
    Scope:    decision D31
    """
    # The name as written.
    if key in WRITTEN:
        # Shown when the master has no such record.
        setattr(line, WRITTEN[key], cell["text"][:160])
    # The value; a vessel is a name in the plan and a record on a linked line.
    done = (
        vessel_from_plan(line, cell["text"]) if key == "vessel" else store_values(line, {key: cell["value"]})
    )
    # The plan's text, and no longer a person's value.
    line.plan_values[key] = cell["text"]
    # Forget the hand change.
    line.touched.pop(key, None)
    # Saved, with everything that follows.
    return " ".join(save_changes(line, done, user))
