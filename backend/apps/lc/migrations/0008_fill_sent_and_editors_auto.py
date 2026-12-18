"""Module: lc / fill the sent date and the editors of packs made before those columns existed.
Without the sent date a pack the bank already has looks unsent: it would be cancelled when the drafts
are made again, and MIS would show no date. Without the editors a user could approve an own change.
Scope: BRD S5-A09, S5-X04, S6-F17; default Q10
"""

from django.db import migrations

# States in which the bank has the pack.
SENT = ("sent", "issued")
# Commands that change a pack's content.
EDITS = ("CMD_editSwift", "CMD_setDeclaration")


def rows_of(audit, pack, actions: tuple):
    """Purpose:  The audit rows of some commands on a pack's trade.
    Inputs:   audit - the AuditEntry model; pack - the LC application; actions - audit actions.
    Output:   queryset, newest first.
    Errors:   none.
    Security: OWASP A09 - read only.
    Scope:    BRD S5-A09
    """
    # Commands are written on the trade.
    rows = audit.objects.filter(record_type="trades.Trade", record_id=str(pack.trade_id))
    # By a person.
    return rows.filter(action__in=actions, actor__isnull=False).order_by("-created_at", "-pk")


def fill_sent(audit, pack) -> None:
    """Purpose:  Give a pack the bank already has its sent date and sender.
    Inputs:   audit - the AuditEntry model; pack - a pack without a sent date; saved by the caller.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-X04
    """
    # The send command that names the pack's bank, if it is in the history.
    row = rows_of(audit, pack, ("CMD_emailPack",)).filter(note__contains=pack.bank.name).first()
    # The email's own times; a failed email was never sent.
    email = pack.sent_email if pack.sent_email and pack.sent_email.status != "failed" else None
    # Email first, then the command; an issued LC counts from its last change when neither is known.
    moments = [getattr(email, "sent_at", None), getattr(email, "created_at", None)]
    # The best one there is.
    known = next(filter(None, [*moments, getattr(row, "created_at", None)]), None)
    # A pack that was never sent stays without a date.
    pack.sent_at = known or (pack.updated_at if pack.status in SENT else None)
    # Who sent it.
    pack.sent_by_id = getattr(row, "actor_id", None) if pack.sent_at else None


def fill_packs(apps, schema_editor) -> None:
    """Purpose:  Fill both columns on every pack.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 four eyes - everyone who changed any pack of the trade counts as an editor here,
              because old history rows do not name the pack for certain.
    Scope:    default Q10
    """
    # Models as they are at this migration.
    audit, packs = apps.get_model("core", "AuditEntry"), apps.get_model("lc", "LCApplication")
    # Every pack.
    for pack in packs.objects.select_related("bank", "sent_email"):
        # Its editors.
        pack.editors = sorted(set(rows_of(audit, pack, EDITS).values_list("actor_id", flat=True)))
        # Sent, or sent before it was put on hold.
        if pack.sent_at is None and (pack.status in SENT or pack.sent_email_id):
            # Date and sender.
            fill_sent(audit, pack)
        # These columns only, so the last change of the pack stays as it was.
        packs.objects.filter(pk=pack.pk).update(
            editors=pack.editors, sent_at=pack.sent_at, sent_by_id=pack.sent_by_id
        )


class Migration(migrations.Migration):
    """Register the fill step."""

    # After both columns, and the audit values.
    dependencies = [
        ("lc", "0007_pack_editors_auto"),
        ("core", "0006_long_values_auto"),
        ("mailbox", "0007_kept_as_auto"),
    ]
    # Backward leaves the values.
    operations = [migrations.RunPython(fill_packs, migrations.RunPython.noop)]
