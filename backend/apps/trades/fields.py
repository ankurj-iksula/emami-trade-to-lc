"""Module: trades / reviewed-field commands.
The four commands on an extracted field (editField, revertField, checkField, pickValue) for every
document a step reviews. A step plugs its document in with register_doc: the TC (Step 1), the sales
contract (Step 2) and the vessel nomination with its Q88 (Step 3). The body's "doc" picks the
document; it defaults to "tc". The role check uses the area of that document's step.
Scope: BRD S1-A03, S1-M02, S2-W05, S3-A02; default Q2; ADR-001
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from apps.core.audit import Change
from apps.core.engines.commands import Command, refuse, register
from apps.core.errors import ValidationFailed
from apps.core.roles import Area
from apps.extraction import review
from apps.extraction.models import ExtractedField
from apps.trades.models import Trade

# BRD rows of the field commands.
FIELD_BRD = ("S1-A03", "S1-M02", "S2-W05", "S3-A02")


@dataclass(frozen=True)
class ReviewedDoc:
    """One document kind a step reviews field by field."""

    # Area whose change right is needed.
    area: Area
    # Finds the open field the body names; raises when the step is not open.
    field_for: Callable[[Trade, dict], ExtractedField]
    # Setters of values the user chooses from a master, by key; each gets the trade, value and command.
    choices: dict[str, Callable[[Trade, object, dict], Change]] = field(default_factory=dict)
    # What else must follow when a value changed, if anything.
    changed: Callable[[Trade, dict], None] | None = None
    # A field with no value cannot be ticked; the user fills it (Q-S3-M01-1).
    needs_value: bool = False


# Plugged-in documents by the "doc" value of a command.
DOCS: dict[str, ReviewedDoc] = {}


def register_doc(name: str, doc: ReviewedDoc) -> None:
    """Purpose:  Plug in one reviewed document.
    Inputs:   name - the "doc" value ("tc", "contract", "q88"); doc - its area and field finder.
    Output:   none.
    Errors:   ValueError on double registration (a wiring mistake).
    Security: none.
    Scope:    ADR-001
    """
    # One owner per document.
    if name in DOCS:
        # Wiring mistake.
        raise ValueError(f"Document {name} is registered twice.")
    # Store it.
    DOCS[name] = doc


def doc_of(body: dict) -> ReviewedDoc:
    """Purpose:  The plugged-in document a command body names.
    Inputs:   body - the command body.
    Output:   the ReviewedDoc.
    Errors:   ValidationFailed for an unknown document.
    Security: OWASP A03 - known documents only.
    Scope:    ADR-001
    """
    # Known documents only.
    doc = DOCS.get(str(body.get("doc") or "tc"))
    # Unknown.
    if doc is None:
        # Plain message.
        raise ValidationFailed(code="DOC_UNKNOWN", message="This document is not known.")
    # Found.
    return doc


def area_of(body: dict) -> Area:
    """Purpose:  The area a field command changes: the area of the named document.
    Inputs:   body - the command body.
    Output:   the Area.
    Errors:   ValidationFailed from doc_of.
    Security: none.
    Scope:    ADR-001
    """
    # The document's area.
    return doc_of(body).area


def field_in(trade: Trade, body: dict) -> ExtractedField:
    """Purpose:  The open field a command is about.
    Inputs:   trade; body - names "doc" and "key".
    Output:   the field.
    Errors:   as raised by the document's field finder.
    Security: only fields of this trade's own documents are found.
    Scope:    ADR-001
    """
    # Through the document's finder.
    return doc_of(body).field_for(trade, body)


def followed(trade: Trade, body: dict, change: Change) -> Change:
    """Purpose:  Let the document's step bring its records in line with a changed value.
    Inputs:   trade; body - the command body; change - the change just made.
    Output:   the same change.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A02-1 (later steps use the corrected value)
    """
    # The step's own follow-up, if it has one.
    follow = doc_of(body).changed
    # Run it.
    if follow:
        # Records brought in line.
        follow(trade, body)
    # Unchanged change.
    return change


def edit_field(trade: Trade, body: dict, _user) -> Change:
    """Purpose:  Command editField: store the user's corrected value.
    Inputs:   trade; body {"doc", "key", "value"}; _user - unused.
    Output:   the audit sentence.
    Errors:   see field_in and review.set_value.
    Security: none beyond the engine.
    Scope:    BRD S1-A03
    """
    # A value chosen from a master has its own setter.
    choose = doc_of(body).choices.get(str(body["key"]))
    # Chosen from the master.
    if choose:
        # Through its setter.
        return choose(trade, body["value"], body)
    # Changed through the engine.
    return followed(trade, body, review.set_value(field_in(trade, body), body["value"]))


def revert_field(trade: Trade, body: dict, _user) -> Change:
    """Purpose:  Command revertField: put back the value as read.
    Inputs:   trade; body {"doc", "key"}; _user - unused.
    Output:   the audit sentence.
    Errors:   see field_in.
    Security: none beyond the engine.
    Scope:    BRD S1-A03
    """
    # A value chosen from a master has its own setter.
    choose = doc_of(body).choices.get(str(body["key"]))
    # Chosen from the master: cleared.
    if choose:
        # Through its setter.
        return choose(trade, "", body)
    # Put back through the engine.
    return followed(trade, body, review.revert(field_in(trade, body)))


def check_field(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command checkField: the user agrees with the value.
    Inputs:   trade; body {"doc", "key"}; _user - unused.
    Output:   the audit sentence.
    Errors:   see field_in; InvalidTransition for an empty field of a document that needs every value.
    Security: none beyond the engine.
    Scope:    BRD S1-M02; default Q-S3-M01-1
    """
    # The field named.
    item = field_in(trade, body)
    # Nothing there to agree with.
    if doc_of(body).needs_value and not item.final_value:
        # Plain sentence.
        refuse('This field is empty. Fill it in, or write "Not given".', code="FIELD_EMPTY")
    # Change through the engine.
    return review.mark_checked(item)


def pick_value(trade: Trade, body: dict, _user) -> Change:
    """Purpose:  Command pickValue: use the PDF value or the email-body value where they differ.
    Inputs:   trade; body {"doc", "key", "from"}; _user - unused.
    Output:   the audit sentence.
    Errors:   see field_in and review.pick_value.
    Security: none beyond the engine.
    Scope:    BRD S1-D01; default Q2
    """
    # Change through the engine.
    return followed(trade, body, review.pick_value(field_in(trade, body), body["from"]))


def register_field_commands() -> None:
    """Purpose:  Register the four field commands once.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: none.
    Scope:    ADR-001
    """
    # Edit a value.
    register(Command("editField", area_of, edit_field, ("key", "value"), FIELD_BRD))
    # Put back the value as read.
    register(Command("revertField", area_of, revert_field, ("key",), FIELD_BRD))
    # Agree with a value.
    register(Command("checkField", area_of, check_field, ("key",), FIELD_BRD))
    # Pick the PDF or the email value.
    register(Command("pickValue", area_of, pick_value, ("key", "from"), ("S1-D01",)))
