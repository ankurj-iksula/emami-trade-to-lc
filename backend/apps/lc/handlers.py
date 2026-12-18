"""Module: lc / review and approval commands of a pack.
editSwift and setDeclaration change a draft; submitPack sends it for approval; approvePack and
returnPack are the approval authority's decision. The approver must be a different user from the
one who prepared the pack (Q10). Every change is audited by the command engine.
Scope: BRD S5-A07, S5-A08, S5-A09, S5-W17; defaults Q10, Q13, Q-S5-A08-1
"""

from django.utils import timezone

from apps.core.audit import Change
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.lc import checks, declarations, fields
from apps.lc.blocks import must_be_free
from apps.lc.packs import Status, base_of, mark_changed, open_pack, require_state
from apps.masters.parsers import swift
from apps.trades import steps

# Longest SWIFT field text accepted: 100 lines of 65 characters, as in fields 46A and 47A of the MT 700,
# with their line breaks.
MAX_FIELD_CHARS = 100 * 66


def text_of(value, limit: int) -> str:
    """Purpose:  Read a typed text value.
    Inputs:   value - text or None; limit - longest length accepted.
    Output:   the trimmed text; "" for None.
    Errors:   ValidationFailed for a value that is not text or is too long.
    Security: OWASP A03 - type and size checked.
    Scope:    SOW step 5
    """
    # None reads as empty.
    text = "" if value is None else value
    # Text of a fitting length only.
    if not isinstance(text, str) or len(text) > limit:
        # Plain message.
        raise ValidationFailed(code="VALUE_INVALID", message=f"Enter a text of at most {limit} characters.")
    # Trimmed.
    return text.strip()


def check_editable(spec: fields.FieldDef) -> None:
    """Purpose:  Stop an edit of a field that comes from its source or from the declarations.
    Inputs:   spec - the field.
    Output:   none.
    Errors:   InvalidTransition (409) for a locked or declared field.
    Security: OWASP A04 - locked values cannot be changed through the API.
    Scope:    BRD S5-A08; defaults Q-S5-A08-1, Q-S5-F12-1
    """
    # Locked fields change only in their earlier step.
    if spec.locked:
        # Plain sentence.
        refuse(
            f"{spec.label} comes from {fields.SOURCE_NAMES[spec.source]} and cannot be changed on the draft. "
            "Reopen the earlier step to change it.",
            code="FIELD_LOCKED",
        )
    # The expiry date is a declaration.
    if spec.key in fields.DECLARED:
        # Plain sentence.
        refuse("Enter the expiry date in the declarations.", code="FIELD_DECLARED")


def typed_value(spec: fields.FieldDef, value) -> str:
    """Purpose:  Read a value typed into an LC field.
    Inputs:   spec - the field; value - text or None.
    Output:   the text; a SWIFT code in capitals; "" restores the source.
    Errors:   ValidationFailed for a long text or a SWIFT code of the wrong form.
    Security: OWASP A03 - type, size and form checked.
    Scope:    BRD S5-A08, S5-F08
    """
    # Text of a fitting length.
    text = text_of(value, MAX_FIELD_CHARS)
    # SWIFT codes follow the Bank Master's own rule.
    return swift(text) if spec.key in fields.SWIFT_CODES else text


def note_editor(app, user) -> None:
    """Purpose:  Remember who changed a pack, so this user does not approve it.
    Inputs:   app - the pack, saved by the caller; user - who changed it.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 four eyes - kept on the pack, so another bank's pack is not affected.
    Scope:    default Q10
    """
    # Each user once.
    app.editors = sorted({*app.editors, user.pk})


def edit_swift(trade, body: dict, user) -> Change:
    """Purpose:  Command editSwift: change one SWIFT field of a draft; an empty value restores the source.
    Inputs:   trade; body {"line", "key", "value"}; user - who changes it.
    Output:   the audit sentence with the old and the new value.
    Errors:   ValidationFailed, NotFound, InvalidTransition (locked field or pack not a draft).
    Security: OWASP A09 - old and new values go to the audit trail.
    Scope:    BRD S5-A08, S5-W05; default Q-S5-A08-1
    """
    # The draft.
    app = open_pack(trade, body)
    # Drafts only.
    require_state(app, {Status.DRAFT}, "Return the pack to draft before changing a field.")
    # The field, checked.
    spec = fields.spec_of(body["key"])
    # Locked and declared fields are refused.
    check_editable(spec)
    # New value and the value it replaces.
    value, old = (
        typed_value(spec, body.get("value")),
        fields.final_of(app, base_of(app)).get(spec.key, ""),
    )
    # Store or clear the change.
    app.overrides = {key: text for key, text in app.overrides.items() if key != spec.key} | (
        {spec.key: value} if value else {}
    )
    # Documents must be generated again.
    mark_changed(app)
    # By whom.
    note_editor(app, user)
    # Save.
    app.save(update_fields=["overrides", "editors", "generated_at", "updated_at"])
    # Field with the old and the new value; an empty value restored the source.
    new = fields.final_of(app, base_of(app)).get(spec.key, "")
    # Sentence says which bank's draft.
    return Change(f"{'Changed' if value else 'Restored'} {spec.title} for {app.name}", spec.title, old, new)


def set_declaration(trade, body: dict, user) -> Change:
    """Purpose:  Command setDeclaration: set FEMA, OGL, insurance value, policy copy or expiry on a draft.
    Inputs:   trade; body {"line", "key", "value"}; user - who sets it.
    Output:   the audit sentence.
    Errors:   ValidationFailed, NotFound, InvalidTransition.
    Security: OWASP A03 - each key has its own checker.
    Scope:    BRD S5-F12, S5-F17..S5-F19, S5-D08
    """
    # The draft.
    app = open_pack(trade, body)
    # Drafts only.
    require_state(app, {Status.DRAFT}, "Return the pack to draft before changing a declaration.")
    # Check and store the value.
    change = declarations.change(app, body["key"], body["value"])
    # Documents must be generated again.
    mark_changed(app)
    # By whom.
    note_editor(app, user)
    # Save.
    app.save()
    # Plain words with the old and the new value.
    return change


def submit_pack(trade, body: dict, user) -> str:
    """Purpose:  Command submitPack: send a complete, generated draft for approval.
    Inputs:   trade; body {"line"}; user - who submits.
    Output:   the audit sentence.
    Errors:   InvalidTransition naming every missing item.
    Security: OWASP A04 - completeness is checked on the server.
    Scope:    BRD S5-A09, S5-W17, S5-F17..S5-F19
    """
    # The draft.
    app = open_pack(trade, body)
    # Drafts only.
    require_state(app, {Status.DRAFT}, "Only a draft pack can be submitted.")
    # Nothing from an earlier step keeps it back.
    must_be_free(app)
    # What is missing.
    problems = checks.submit_problems(app, base_of(app))
    # Refuse with every reason.
    if problems:
        # One sentence list.
        refuse("The pack cannot be submitted yet. " + " ".join(problems), code="PACK_NOT_READY")
    # Submitted.
    app.status, app.submitted_by, app.submitted_at, app.return_reason = (
        Status.SUBMITTED,
        user,
        timezone.now(),
        "",
    )
    # Save.
    app.save()
    # Audit sentence.
    return f"Submitted the LC pack for {app.name} for approval"


def decide(app, status: str, user, reason: str) -> None:
    """Purpose:  Record the approval authority's decision on a pack.
    Inputs:   app - the pack; status - approved or draft; user - who decides; reason - for a return.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who decided and when is kept.
    Scope:    BRD S5-W17, S5-A09
    """
    # Decision.
    app.status, app.decided_by, app.decided_at, app.return_reason = status, user, timezone.now(), reason
    # Save.
    app.save()


def approve_pack(trade, body: dict, user) -> str:
    """Purpose:  Command approvePack: approve a submitted pack.
    Inputs:   trade; body {"line"}; user - the approver.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the pack is not submitted or the approver prepared it.
    Security: OWASP A04 four eyes - the approver is never the preparer or the submitter (Q10).
    Scope:    BRD S5-A09; default Q10
    """
    # The pack.
    app = open_pack(trade, body)
    # Submitted packs only.
    require_state(app, {Status.SUBMITTED}, "Only a submitted pack can be approved.")
    # Nothing from an earlier step keeps it back.
    must_be_free(app)
    # A second user: not the preparer, the submitter, or anyone who changed a pack field.
    if user.pk in {app.generated_by_id, app.submitted_by_id, *app.editors}:
        # Plain sentence.
        refuse("A different user must approve the pack. You prepared or changed it.", code="SAME_USER")
    # Approved.
    decide(app, Status.APPROVED, user, "")
    # Audit sentence.
    return f"Approved the LC pack for {app.name}"


def return_pack(trade, body: dict, user) -> str:
    """Purpose:  Command returnPack: send a submitted or approved pack back to draft with a reason.
    Inputs:   trade; body {"line", "reason"}; user - who returns it.
    Output:   the audit sentence.
    Errors:   ValidationFailed without a reason; InvalidTransition for other states.
    Security: OWASP A09 - the reason is kept on the pack and in the audit.
    Scope:    BRD S5-W17, S5-A09 (a returned draft goes back to LC preparation)
    """
    # The pack and the reason.
    app, reason = open_pack(trade, body), steps.reason_of(body)
    # Before it is sent.
    require_state(
        app, {Status.SUBMITTED, Status.APPROVED}, "Only a submitted or approved pack can be returned."
    )
    # Back to draft.
    decide(app, Status.DRAFT, user, reason)
    # Audit sentence.
    return f"Returned the LC pack for {app.name}: {reason}"
