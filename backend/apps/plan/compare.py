"""Module: plan / comparing a new version of the plan with the LC lines.
Clear changes are applied at once. A person decides only when a person changed the same value before, when a
value was not read clearly, or when a line is no longer in the plan. A line at the bank never changes.
Scope: decision D31
"""

from copy import copy

from apps.core.audit import record_action
from apps.mailbox.panel import thresholds
from apps.plan import hooks
from apps.plan.cells import Cell
from apps.plan.edit import from_plan, store_values
from apps.plan.fields import FIELDS, WRITTEN
from apps.plan.lines import is_locked, live_lines
from apps.plan.matching import norm, pair
from apps.plan.models import LCLine, PlanChange, PlanVersion

# Reason shown for a line that the bank already has.
AT_BANK = "The LC application was already given to the bank."
# Result of a clear value, by "the line already says so".
DONE = {True: "Already so", False: "Applied"}
# The kinds of question.
Question = PlanChange.Question


def is_clear(key: str, cell: Cell) -> bool:
    """Purpose:  Say whether a cell was read well enough to use without asking.
    Inputs:   key - the value's key; cell - the cell.
    Output:   True for a clear value; a commodity is always clear, because the trade decides it.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Above the "high" threshold of the settings.
    sure = cell.value is not None and cell.confidence >= thresholds()["high"]
    # The commodity is never asked.
    return sure or key == "commodity"


def note(version: PlanVersion, line: LCLine, cell: Cell, **result) -> PlanChange:
    """Purpose:  Add one row to the change list of a version.
    Inputs:   version, line, cell - what changed; result - key, before, after, question, result, why.
    Output:   the row.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # The value stays with the row, so an answer can apply it later.
    value = {"value": cell.value, "text": cell.text}
    # Stored.
    return PlanChange.objects.create(
        version=version, line=line, value=value, confidence=cell.confidence, **result
    )


def would_be(line: LCLine, key: str, cell: Cell) -> tuple[str, bool]:
    """Purpose:  What a line would show with a new value, without changing it.
    Inputs:   line - the line; key, cell - the new value.
    Output:   (the text, would the line leave its trade).
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # A value that could not be read is shown as written.
    if cell.value is None:
        # As in the file.
        return cell.text, False
    # A copy takes the value.
    trial = copy(line)
    # A free line shows the plan's own vessel name.
    trial.trade = None if key == "vessel" else line.trade
    # Not saved.
    store_values(trial, {key: cell.value})
    # As shown, and whether another supplier takes it off its trade.
    return FIELDS[key].show(trial), key == "supplier" and trial.trade != line.trade


def question_for(line: LCLine, key: str, cell: Cell, leaves: bool) -> str:
    """Purpose:  Say whether a person must decide on a changed value.
    Inputs:   line, key, cell - the change; leaves - the line would leave its trade.
    Output:   the kind of question, or an empty text.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Not read clearly.
    if not is_clear(key, cell):
        # A person looks at it.
        return Question.LOW
    # Changed by a person before, or tied to the trade.
    return Question.CONFLICT if key in line.touched or leaves else ""


def compare_value(version: PlanVersion, line: LCLine, key: str, cell: Cell) -> None:
    """Purpose:  Handle one value that differs from the last plan.
    Inputs:   version, line, key, cell - what changed.
    Output:   none.
    Errors:   none.
    Security: a line at the bank is never changed.
    Scope:    decisions D31, D32
    """
    # Shown before and after.
    before, (after, leaves) = FIELDS[key].show(line), would_be(line, key, cell)
    # For the change list.
    texts = {"key": key, "before": before[:200], "after": after[:200]}
    # At the bank.
    if is_locked(line):
        # Only listed; the next version compares with this one.
        line.plan_values[key] = cell.text
        # The reason.
        note(version, line, cell, result="Not updated", why=AT_BANK, **texts)
        # Nothing changes.
        return
    # The line already says so.
    same = cell.value is not None and before == after
    # Whether a person must decide.
    question = "" if same else question_for(line, key, cell, leaves)
    # Asked.
    if question:
        # The line stays as it is.
        note(version, line, cell, question=question, **texts)
        # Until somebody answers.
        return
    # Used; also when nothing differs, because the plan's value now counts.
    why = use_value(line, key, cell)
    # Listed.
    note(version, line, cell, result=DONE[same], why=why[:300], **texts)


def use_value(line: LCLine, key: str, cell: Cell) -> str:
    """Purpose:  Put a clear value of the plan on a line.
    Inputs:   line, key, cell - the value.
    Output:   sentences about what was removed.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # By the system, so no user.
    return from_plan(line, key, {"value": cell.value, "text": cell.text}, None)


def is_new_text(line: LCLine, key: str, cell: Cell) -> bool:
    """Purpose:  Say whether a cell says something else than the last plan.
    Inputs:   line; key - the value; cell - of the new plan.
    Output:   False for the same text and for an empty cell.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Compared text.
    text = norm(cell.text)
    # Filled and different.
    return bool(text) and text != norm(line.plan_values.get(key))


def changed_keys(line: LCLine, cells: dict[str, Cell]) -> list[str]:
    """Purpose:  The values of a row that changed since the last plan.
    Inputs:   line - its line; cells - the row.
    Output:   keys in the order they are applied.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Compared with the last plan, not with the line.
    return [key for key in FIELDS if key in cells and is_new_text(line, key, cells[key])]


def update_line(version: PlanVersion, line: LCLine, cells: dict[str, Cell]) -> None:
    """Purpose:  Compare one row with its line.
    Inputs:   version; line; cells - the row.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D31; BRD S4-A02
    """
    # Seen in this version; the trade it is on now.
    line.version, left = version, line.trade
    # Finance may number its rows again.
    line.reference = getattr(cells.get("ref"), "text", "")[:60] or line.reference
    # Each changed value.
    for key in changed_keys(line, cells):
        # Used, asked or left.
        compare_value(version, line, key, cells[key])
    # What the plan says now.
    line.save()
    # Draft, quote and steps.
    hooks.run_settled(line, None, left)


def new_line(version: PlanVersion, cells: dict[str, Cell], clear: dict[str, Cell]) -> LCLine:
    """Purpose:  Store the line of a new row.
    Inputs:   version - the version; cells - the row; clear - its values that were read well.
    Output:   the saved line.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Number of the line in the file, when it has one.
    reference = getattr(cells.get("ref"), "text", "")[:60]
    # Names as written.
    names = {WRITTEN[key]: cells[key].text[:160] for key in WRITTEN.keys() & cells.keys()}
    # The line, saved once so that it has its number.
    line = LCLine.objects.create(version=version, reference=reference, **names)
    # Clear values.
    store_values(line, {key: cell.value for key, cell in clear.items()})
    # The next version is compared with these texts.
    line.plan_values = {key: cell.text for key, cell in clear.items()}
    # Saved.
    line.save()
    # The line.
    return line


def add_line(version: PlanVersion, cells: dict[str, Cell]) -> LCLine:
    """Purpose:  Make the line of a new row.
    Inputs:   version - the version; cells - the row.
    Output:   the line.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # What the row says.
    filled = {key: cells[key] for key in changed_keys(LCLine(), cells)}
    # What was read well.
    clear = {key: cell for key, cell in filled.items() if is_clear(key, cell)}
    # The line with its clear values.
    line = new_line(version, cells, clear)
    # In the change list.
    note(version, line, Cell(None, ""), after=f"{line}"[:200], result="New line")
    # The rest is asked.
    for key in filled.keys() - clear.keys():
        # As it would be shown.
        after = would_be(line, key, filled[key])[0][:200]
        # One question.
        note(version, line, filled[key], key=key, after=after, question=Question.LOW)
    # In the history.
    record_action(None, "LINE_ADDED", line, f"{line} came with version {version.number} of the LC plan")
    # The line.
    return line


def note_missing(version: PlanVersion, line: LCLine) -> None:
    """Purpose:  Handle a line that is not in the new version; it is never removed by itself.
    Inputs:   version - the version; line - the line.
    Output:   none.
    Errors:   none.
    Security: nothing is deleted.
    Scope:    decision D31
    """
    # At the bank: it stays.
    if is_locked(line):
        # Listed only.
        note(version, line, Cell(None, ""), result="Not in the plan", why=f"{AT_BANK} It stays.")
    # A line a person decided to keep has no version and is not asked again.
    elif line.version_id is not None:
        # Remove or keep.
        note(version, line, Cell(None, ""), question=Question.MISSING)


def close_earlier(version: PlanVersion) -> None:
    """Purpose:  Put a new version in the place of the one in use.
    Inputs:   version - the new version.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D31 (open questions come back if the new version still differs)
    """
    # Versions before.
    PlanVersion.objects.filter(status=PlanVersion.Status.IN_USE).update(status=PlanVersion.Status.REPLACED)
    # Their open questions.
    PlanChange.objects.filter(result="").update(result=f"Replaced by version {version.number}")


def left_out(skipped: list[int]) -> str:
    """Purpose:  Say which rows of the file were not read.
    Inputs:   skipped - row numbers.
    Output:   one sentence, or "".
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The first ones are enough.
    rows = ", ".join(map(str, skipped[:20]))
    # Plain words.
    return f"Not read, because the values do not follow the columns: row {rows}." if rows else ""


def apply_rows(version: PlanVersion, reading: tuple[list, list], user) -> None:
    """Purpose:  Put a read version in use.
    Inputs:   version; reading - the rows, and the numbers of the rows left out; user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D31; BRD S4-A02
    """
    # Lines and rows left out.
    rows, skipped = reading
    # The version before.
    close_earlier(version)
    # Rows and the lines they belong to.
    pairs, left = pair(rows, list(live_lines()))
    # Each row.
    for index, cells in enumerate(rows):
        # A known line.
        if index in pairs:
            # Compared.
            update_line(version, pairs[index], cells)
        # A new one.
        else:
            # Added.
            add_line(version, cells)
    # Lines that are not in the file.
    for line in left:
        # A person decides.
        note_missing(version, line)
    # In use.
    version.status, version.reason = PlanVersion.Status.IN_USE, left_out(skipped)[:300]
    # Its size.
    version.line_count = len(rows)
    # Stored.
    version.save()
    # History.
    record_action(
        user, "PLAN_READ", version, f"Read version {version.number} of the LC plan: {len(rows)} lines"
    )
