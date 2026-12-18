"""Migration: the one held revision of a trade becomes a list, so a second one never replaces it (Q1, Q5)."""

from django.db import migrations


def to_list(apps, _schema_editor) -> None:
    """Purpose:  Move each trade's held revision into the new list.
    Inputs:   apps - historical models; _schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Trades with a held revision.
    for trade in apps.get_model("trades", "Trade").objects.filter(step_notes__has_key="revision"):
        # The old note becomes the only entry.
        trade.step_notes["revisions"] = [trade.step_notes.pop("revision")]
        # Save one column.
        trade.save(update_fields=["step_notes"])


def to_single(apps, _schema_editor) -> None:
    """Purpose:  Put the oldest held revision back into the single note.
    Inputs:   apps - historical models; _schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    defaults Q1, Q5
    """
    # Trades with a list.
    for trade in apps.get_model("trades", "Trade").objects.filter(step_notes__has_key="revisions"):
        # Entries of the list.
        held = trade.step_notes.pop("revisions")
        # Oldest one, when there is one.
        trade.step_notes |= {"revision": held[0]} if held else {}
        # Save one column.
        trade.save(update_fields=["step_notes"])


class Migration(migrations.Migration):
    """Data only."""

    dependencies = [("trades", "0005_commodity_choice_auto")]

    operations = [migrations.RunPython(to_list, to_single)]
