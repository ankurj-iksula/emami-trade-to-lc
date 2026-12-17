"""Module: extraction / line-by-line review.
The user's actions on extracted fields (approve, edit, reject each line) and the read-out of the
values a step module may use. The area that guards each document kind comes from KIND_AREAS.
Scope: SOW steps 1-4 (user reviews and confirms extracted details)
"""

from django.db import transaction

from apps.core.audit import record_action
from apps.core.errors import InvalidTransition, ValidationFailed
from apps.core.roles import Area, require_change
from apps.extraction.models import ExtractedField, Extraction
from apps.mailbox.models import DocumentKind

# Which area's change right is needed to review each kind of document.
KIND_AREAS = {
    DocumentKind.TRADE_CONFIRMATION: Area.TRADE_CONFIRMATION,
    DocumentKind.SALES_CONTRACT: Area.SALES_CONTRACT,
    DocumentKind.VESSEL_NOMINATION: Area.VESSEL,
    DocumentKind.VESSEL_UPDATE: Area.VESSEL,
    DocumentKind.BANK_QUOTE: Area.FINANCING,
}
# Longest value a user may type.
VALUE_MAX_CHARS = 2000
# Decisions a user may set on a line.
USER_DECISIONS = frozenset({ExtractedField.Review.APPROVED, ExtractedField.Review.REJECTED})


def area_of(extraction: Extraction) -> Area:
    """Purpose:  Give the area that guards an extraction.
    Inputs:   extraction - the extraction.
    Output:   the area.
    Errors:   InvalidTransition for kinds nobody reviews.
    Security: OWASP A01 - every review action is checked against this area.
    Scope:    SOW steps 1-4
    """
    # Known kinds only.
    if extraction.kind not in KIND_AREAS:
        # Other emails are not reviewed.
        raise InvalidTransition(code="EXTRACTION_NOT_REVIEWABLE", message="This document is not reviewed.")
    # Area for the kind.
    return KIND_AREAS[extraction.kind]


def ensure_open(extraction: Extraction) -> None:
    """Purpose:  Stop changes to an extraction that is already confirmed or rejected.
    Inputs:   extraction - the extraction.
    Output:   none.
    Errors:   InvalidTransition when it is closed.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Only ready extractions change.
    if extraction.status != Extraction.Status.READY:
        # Closed.
        raise InvalidTransition(code="EXTRACTION_CLOSED", message="This document is already reviewed.")


def edit_field(field: ExtractedField, value: str, user) -> ExtractedField:
    """Purpose:  Replace a field's value with the user's correction.
    Inputs:   field - the line; value - corrected text; user - who edits.
    Output:   the saved line, marked EDITED.
    Errors:   AccessDenied, InvalidTransition, ValidationFailed for an over-long value.
    Security: OWASP A01 role check; A09 audit with field key only (no value).
    Scope:    SOW steps 1-4
    """
    # Role for this kind of document.
    require_change(user, area_of(field.extraction))
    # No edits after review.
    ensure_open(field.extraction)
    # Limit size.
    if len(value) > VALUE_MAX_CHARS:
        # Refuse.
        raise ValidationFailed(code="FIELD_VALUE_TOO_LONG", message="The value is too long.")
    # New value and decision.
    field.edited_value, field.review = value.strip(), ExtractedField.Review.EDITED
    # Line and audit together.
    with transaction.atomic():
        # Save two columns.
        field.save(update_fields=["edited_value", "review"])
        # Audit names the field only.
        record_action(user, "FIELD_EDITED", field.extraction, field.key)
    # Saved line.
    return field


def decide_field(field: ExtractedField, decision: str, user) -> ExtractedField:
    """Purpose:  Approve or reject one line.
    Inputs:   field - the line; decision - "approved" or "rejected"; user - who decides.
    Output:   the saved line.
    Errors:   AccessDenied, InvalidTransition, ValidationFailed for an unknown decision.
    Security: OWASP A01 role check; A09 audit.
    Scope:    SOW step 2 (line-wise validation grid)
    """
    # Role for this kind of document.
    require_change(user, area_of(field.extraction))
    # No decisions after review.
    ensure_open(field.extraction)
    # Known decisions only.
    if decision not in USER_DECISIONS:
        # Refuse.
        raise ValidationFailed(code="FIELD_DECISION_UNKNOWN", message="Choose approve or reject.")
    # New decision.
    field.review = decision
    # Line and audit together.
    with transaction.atomic():
        # Save the column.
        field.save(update_fields=["review"])
        # Audit with the decision.
        record_action(user, f"FIELD_{decision.upper()}", field.extraction, field.key)
    # Saved line.
    return field


def values_of(extraction: Extraction) -> dict[str, str]:
    """Purpose:  Give the usable values of an extraction by key.
    Inputs:   extraction - the extraction.
    Output:   {key: value} for every non-rejected line with a value.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Edited value wins; rejected lines are left out.
    return {
        item.key: item.final_value
        for item in extraction.fields.exclude(review=ExtractedField.Review.REJECTED)
        if item.final_value
    }


def labels_of(extraction: Extraction) -> dict[str, str]:
    """Purpose:  Give the labels of an extraction's fields in screen order.
    Inputs:   extraction - the extraction.
    Output:   {key: label}.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Screen order comes from the model ordering.
    return {item.key: item.label for item in extraction.fields.all()}


def close(extraction: Extraction, status: str, user) -> None:
    """Purpose:  Mark an extraction confirmed or rejected after its step decided.
    Inputs:   extraction - the extraction; status - CONFIRMED or REJECTED; user - who decided.
    Output:   none.
    Errors:   none.
    Security: none; the step module already checked the role.
    Scope:    SOW steps 1-4
    """
    # Final state and reviewer.
    extraction.status, extraction.reviewed_by = status, user
    # Save two columns.
    extraction.save(update_fields=["status", "reviewed_by"])
