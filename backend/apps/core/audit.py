"""Module: core / audit writer.
The only function that writes audit rows. Every module calls record_action after a change.
Scope: SOW steps 1-6
"""

from dataclasses import dataclass
from functools import reduce
from operator import or_

from django.db.models import Q, QuerySet

from apps.core.models import AuditEntry

# Longest field name kept.
FIELD_MAX_CHARS = 120
# Longest note or value kept; longer ones are cut, never rejected.
NOTE_MAX_CHARS = 500


@dataclass(frozen=True)
class Change:
    """An audit sentence about one field a user changed, with its value before and after."""

    # Sentence for every reader of the trade.
    note: str
    # Field name on screen.
    field: str = ""
    # Value before; shown in the audit log only.
    old: str = ""
    # Value after; shown in the audit log only.
    new: str = ""


def record_action(actor, action: str, record, note: "str | Change" = "") -> AuditEntry:
    """Purpose:  Write one audit row for an action on a business record.
    Inputs:   actor - the user, or None for the system; action - upper-case action code;
              record - the saved model instance; note - short text, or a Change with the old and new value.
    Output:   the saved audit row.
    Errors:   none beyond database errors, which stop the caller's transaction.
    Security: OWASP A09 - the note never holds a changed value; the values have their own columns.
    Scope:    SOW steps 1-6
    """
    # Every note in one form.
    change = note if isinstance(note, Change) else Change(note)
    # Name the record by app and model, for example trades.TradeConfirmation.
    record_type = f"{record._meta.app_label}.{record.__class__.__name__}"
    # Save the row; long texts are cut to the column size.
    return AuditEntry.objects.create(
        actor=actor,
        action=action,
        record_type=record_type,
        record_id=str(record.pk),
        note=change.note[:NOTE_MAX_CHARS],
        field=change.field[:FIELD_MAX_CHARS],
        # Whole values: a change at the end of a long text must be visible.
        old_value=change.old,
        new_value=change.new,
        trade_ref=trade_ref_of(record),
    )


def trade_ref_of(record) -> str:
    """Purpose:  Name the trade a record belongs to, for the trade's history.
    Inputs:   record - a saved model instance.
    Output:   the trade id as text; empty when the record has no trade.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4 audit trail; every step's history panel
    """
    # A trade is its own trade.
    if record._meta.label == "trades.Trade":
        # Its own id.
        return str(record.pk)
    # Step records carry a trade_id column; master data has none.
    return str(getattr(record, "trade_id", "") or "")


def trade_history(trade_id) -> QuerySet:
    """Purpose:  Give every audit row of one trade, newest first.
    Inputs:   trade_id - the trade's id.
    Output:   queryset of audit rows with their actors.
    Errors:   none.
    Security: none.
    Scope:    every step's history panel
    """
    # One indexed lookup.
    return AuditEntry.objects.filter(trade_ref=str(trade_id)).select_related("actor")


def record_key(record) -> Q:
    """Purpose:  Build the audit filter for one record.
    Inputs:   record - a saved model instance.
    Output:   a filter on record type and id.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-6
    """
    # Same naming as record_action.
    return Q(record_type=f"{record._meta.app_label}.{record.__class__.__name__}", record_id=str(record.pk))


def history_for(records) -> QuerySet:
    """Purpose:  Give the audit rows of several records together, newest first.
    Inputs:   records - model instances; None entries are skipped.
    Output:   queryset of audit rows with their actors.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-6 (audit trail shown on each record)
    """
    # Filters for the records that exist.
    keys = [record_key(record) for record in records if record is not None]
    # No records, no rows.
    if not keys:
        # Empty result.
        return AuditEntry.objects.none()
    # Any of the records.
    return AuditEntry.objects.filter(reduce(or_, keys)).select_related("actor")
