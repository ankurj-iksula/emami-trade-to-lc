"""Module: extraction / field review engine.
The one set of operations on extracted fields, shared by every step that reviews a document:
find a field, edit it, revert it, mark it checked, decide a line, and read the screen shapes and the
usable values. Role checks and the audit row are done by the command engine, never here (ADR-001).
Scope: SOW steps 1-4 (user reviews every extracted value), BRD S1-A03, S2-A03, S3-A03, S4-A04
"""

from apps.core.audit import Change
from apps.core.errors import InvalidTransition, NotFound, ValidationFailed
from apps.extraction.models import ExtractedField, Extraction
from apps.masters.models import setting

# Longest value a user may type.
VALUE_MAX_CHARS = 2000
# Line states a user may set; "edited" is set by a new value.
LINE_STATES = frozenset({"pending", "approved", "rejected"})
# Reviews that count as checked by a person.
CHECKED_REVIEWS = frozenset({ExtractedField.Review.APPROVED, ExtractedField.Review.EDITED})


def high_threshold() -> float:
    """Purpose:  The confidence (0 to 1) at or above which a field counts as checked without a click.
    Inputs:   none.
    Output:   the threshold; 1.01 (never) when the setting is empty or not a number.
    Errors:   none.
    Security: none.
    Scope:    docs/OPEN_QUESTIONS.md (thresholds are an admin setting)
    """
    # Setting in percent.
    text = setting("confidence_high")
    # Empty or bad setting: every field needs a click.
    return int(text) / 100 if text.isdigit() else 1.01


def ensure_open(extraction: Extraction) -> None:
    """Purpose:  Stop changes to a document that is already confirmed or rejected.
    Inputs:   extraction - the document.
    Output:   none.
    Errors:   InvalidTransition (409).
    Security: OWASP A04 - a closed document cannot change behind an approval.
    Scope:    SOW steps 1-4
    """
    # Only documents waiting for review change.
    if extraction.status != Extraction.Status.READY:
        # Plain message.
        raise InvalidTransition(code="EXTRACTION_CLOSED", message="This document is already reviewed.")


def field_of(extraction: Extraction | None, key: str) -> ExtractedField:
    """Purpose:  Find one field of an open document by key.
    Inputs:   extraction - the document or None; key - the field key.
    Output:   the field.
    Errors:   NotFound; InvalidTransition when the document is closed.
    Security: OWASP A01 - fields are looked up only inside the trade's own document.
    Scope:    SOW steps 1-4
    """
    # The step has no document yet.
    if extraction is None:
        # Same answer as a missing field.
        raise NotFound(code="FIELD_NOT_FOUND", message="This field was not found.")
    # Closed documents do not change.
    ensure_open(extraction)
    # The field, if it exists.
    found = extraction.fields.filter(key=str(key)).first()
    # Missing key.
    if found is None:
        # Plain message.
        raise NotFound(code="FIELD_NOT_FOUND", message="This field was not found.")
    # Found.
    return found


def field_at(extraction: Extraction | None, index) -> ExtractedField:
    """Purpose:  Find one field of an open document by its position on screen.
    Inputs:   extraction - the document or None; index - position from 0.
    Output:   the field.
    Errors:   ValidationFailed for a bad index; NotFound; InvalidTransition.
    Security: OWASP A03 - the index is checked to be a whole number in range.
    Scope:    SOW step 2 (contract lines)
    """
    # Lines in screen order.
    fields = list(extraction.fields.all()) if extraction else []
    # Whole number in range only.
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(fields):
        # Plain message.
        raise ValidationFailed(code="LINE_INVALID", message="This line was not found.")
    # Closed documents do not change.
    ensure_open(extraction)
    # The line.
    return fields[index]


def set_value(field: ExtractedField, value) -> Change:
    """Purpose:  Store the user's corrected value on a field.
    Inputs:   field - the field; value - the new value.
    Output:   the Change for the audit trail.
    Errors:   ValidationFailed for a value that is not text or too long.
    Security: OWASP A03 - text only, limited size; stored, never run.
    Scope:    SOW steps 1-4
    """
    # Text of limited size only.
    if not isinstance(value, str) or len(value) > VALUE_MAX_CHARS:
        # Plain message.
        raise ValidationFailed(code="FIELD_VALUE_INVALID", message="Enter a text of up to 2000 characters.")
    # Value before.
    old = field.final_value
    # The same value as read is not an edit.
    unchanged = value.strip() == field.extracted_value
    # New value and review state.
    field.edited_value = "" if unchanged else value.strip()
    # An unchanged value still counts as checked by the user.
    field.review = ExtractedField.Review.APPROVED if unchanged else ExtractedField.Review.EDITED
    # Save two columns.
    field.save(update_fields=["edited_value", "review"])
    # Field with the old and the new value.
    return Change(edit_sentence(field), field.label, old, field.final_value)


def edit_sentence(field: ExtractedField) -> str:
    """Purpose:  The audit sentence of an edit; a value that was not in the document is entered by hand.
    Inputs:   field - the edited field.
    Output:   the sentence.
    Errors:   none.
    Security: OWASP A09 - the history tells a correction from a typed value.
    Scope:    defaults Q-S1-M01-1, Q-S2-M01-1, Q-P-X23-1
    """
    # Nothing was read, or a reading was corrected.
    return f"Edited {field.label}" if field.extracted_value else f"Entered by hand: {field.label}"


def revert(field: ExtractedField) -> Change:
    """Purpose:  Put back the value the reader found and clear the user's check.
    Inputs:   field - the field.
    Output:   the Change for the audit trail.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Value before.
    old = field.final_value
    # Back to the reading.
    field.edited_value, field.review = "", ExtractedField.Review.PENDING
    # Save two columns.
    field.save(update_fields=["edited_value", "review"])
    # Field with the old and the new value.
    return Change(f"Reverted {field.label}", field.label, old, field.final_value)


def mark_checked(field: ExtractedField) -> str:
    """Purpose:  Record that the user checked a field's value and agrees with it.
    Inputs:   field - the field.
    Output:   the audit sentence.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Keep an edit as an edit.
    if field.review != ExtractedField.Review.EDITED:
        # Checked as read.
        field.review = ExtractedField.Review.APPROVED
        # Save one column.
        field.save(update_fields=["review"])
    # Audit sentence.
    return f"Checked {field.label}"


def pick_value(field: ExtractedField, source) -> Change:
    """Purpose:  The user picks the file value or the email-body value of a field where they differ.
    Inputs:   field - the field; source - "pdf" or "body".
    Output:   the Change for the audit trail.
    Errors:   ValidationFailed for an unknown source; InvalidTransition when nothing differs.
    Security: OWASP A03 - known sources only.
    Scope:    BRD S1-D01; default Q2
    """
    # Known sources only.
    if source not in ("pdf", "body"):
        # Plain message.
        raise ValidationFailed(code="SOURCE_INVALID", message="Pick the PDF value or the email value.")
    # Something must differ.
    if not field.body_value:
        # Plain message.
        raise InvalidTransition(code="NOTHING_TO_PICK", message="The email and the PDF agree on this value.")
    # Value before.
    old = field.final_value
    # The body value becomes the user's value; the file value is kept as read.
    if source == "body":
        # Edited to the body value.
        field.edited_value, field.review = field.body_value, ExtractedField.Review.EDITED
    else:
        # File value checked; a value typed before the pick is taken back.
        field.edited_value, field.review = "", ExtractedField.Review.APPROVED
    # Decided: the difference is gone.
    field.body_value = ""
    # Save the three columns.
    field.save(update_fields=["edited_value", "review", "body_value"])
    # Which document won.
    note = f"Picked the {'email' if source == 'body' else 'PDF'} value of {field.label}"
    # Field with the old and the new value.
    return Change(note, field.label, old, field.final_value)


def set_line(field: ExtractedField, state, value=None) -> str | Change:
    """Purpose:  Approve, reject or reset one contract line, or give it a new value.
    Inputs:   field - the line; state - pending, approved or rejected; value - optional new value.
    Output:   the audit sentence.
    Errors:   ValidationFailed for an unknown state or a bad value.
    Security: OWASP A03 - known states only.
    Scope:    SOW step 2 (manual contract review), BRD S2-A03
    """
    # A changed value is an edit, whatever the state says.
    if value is not None and value != field.final_value:
        # Same path as a field edit.
        return set_value(field, value)
    # Known states only.
    if state not in LINE_STATES:
        # Plain message.
        raise ValidationFailed(code="LINE_STATE_INVALID", message="Choose approve or reject.")
    # New state.
    field.review = state
    # Save one column.
    field.save(update_fields=["review"])
    # Audit sentence.
    return f"Set {field.label} to {state}"


def is_checked(field: ExtractedField, high: float) -> bool:
    """Purpose:  Say whether a field needs no more attention from the user.
    Inputs:   field - the field; high - the confidence threshold (0 to 1).
    Output:   True when a person checked it, or it was read (not worked out) with high confidence and
              not rejected, and no body value waits for a pick.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # An open body-against-file difference always needs the user (default Q2).
    if field.body_value:
        # Not checked yet.
        return False
    # Read as it is, not worked out, and confident enough.
    confident = field.confidence >= high and not field.worked
    # A person's check, or a confident reading nobody rejected.
    return field.review in CHECKED_REVIEWS or (field.review == "pending" and confident)


def checked_by_person(field: ExtractedField) -> bool:
    """Purpose:  Say whether a person confirmed or edited a field that has a value.
    Inputs:   field - the field.
    Output:   True only for a person's check; a confident reading alone never counts.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-1 (the user confirms or edits every vessel field)
    """
    # A value, no open email difference, and a person's decision.
    return bool(field.final_value) and not field.body_value and field.review in CHECKED_REVIEWS


def field_view(field: ExtractedField, high: float) -> dict:
    """Purpose:  One field in the review screen's shape (TcField).
    Inputs:   field - the field; high - the confidence threshold.
    Output:   the TcField dict.
    Errors:   none.
    Security: none.
    Scope:    SOW step 1 (and any reviewed document)
    """
    # Screen shape.
    return {
        "group": field.group,
        "key": field.key,
        "value": field.final_value,
        "original": field.extracted_value,
        "confidence": round(field.confidence * 100),
        "raw": field.source_hint,
        "edited": field.review == ExtractedField.Review.EDITED,
        "checked": is_checked(field, high),
        "found": bool(field.extracted_value),
        "manual": entered_by_hand(field),
        "worked": field.worked and field.review != ExtractedField.Review.EDITED,
        "bodyValue": field.body_value or None,
    }


def entered_by_hand(field: ExtractedField) -> bool:
    """Purpose:  Say whether a user typed the value of a field that was not found in the document.
    Inputs:   field - the field.
    Output:   True for a typed value with nothing read.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S1-M01-1, Q-S2-M01-1, Q-P-X23-1
    """
    # Typed, with nothing read.
    return bool(field.edited_value) and not field.extracted_value


def line_view(field: ExtractedField) -> dict:
    """Purpose:  One contract line in the manual review shape (ManualLine).
    Inputs:   field - the field.
    Output:   the ManualLine dict.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2 (manual contract review)
    """
    # Screen shape.
    return {
        "key": field.label,
        "value": field.final_value,
        "confidence": round(field.confidence * 100),
        "state": field.review,
        "manual": entered_by_hand(field),
    }


def values_of(extraction: Extraction) -> dict[str, str]:
    """Purpose:  Give the usable values of a document by key.
    Inputs:   extraction - the document.
    Output:   key to value; the edited value wins; rejected and empty lines are left out.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Edited value wins; rejected lines are left out.
    fields = extraction.fields.exclude(review=ExtractedField.Review.REJECTED)
    # Non-empty values only.
    return {item.key: item.final_value for item in fields if item.final_value}


def read_values(extraction: Extraction) -> dict[str, str]:
    """Purpose:  Give the values of a document exactly as they were read, without the user's edits.
    Inputs:   extraction - the document.
    Output:   key to value; empty values are left out.
    Errors:   none.
    Security: none.
    Scope:    default Q1 (is a second document a copy of the first?)
    """
    # As read.
    return {item.key: item.extracted_value for item in extraction.fields.all() if item.extracted_value}


def labels_of(extraction: Extraction) -> dict[str, str]:
    """Purpose:  Give the labels of a document's fields in screen order.
    Inputs:   extraction - the document.
    Output:   key to label.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Screen order comes from the model ordering.
    return {item.key: item.label for item in extraction.fields.all()}


def close(extraction: Extraction | None, status: str, user) -> None:
    """Purpose:  Mark a document confirmed, rejected or open again after its step decided.
    Inputs:   extraction - the document, or None for a record typed by hand; status - new
              status; user - who decided.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the reviewer is kept on the document.
    Scope:    SOW steps 1-4
    """
    # Records typed by hand have no document.
    if extraction is None:
        # Nothing to close.
        return
    # Final state and reviewer.
    extraction.status, extraction.reviewed_by = status, user
    # Save two columns.
    extraction.save(update_fields=["status", "reviewed_by"])
