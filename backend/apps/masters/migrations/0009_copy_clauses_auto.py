"""Module: masters / copy supplier clauses into the 46A list.
Fields 46A and 47A now have one list each on the supplier. Existing rows keep their single clause
text: it is copied as it is into the 46A documents list, where the admin can move lines to 47A.
The old text stays in place for now.
Scope: SOW step 5 (supplier-specific standard clauses)
"""

from django.db import migrations


def copy_clauses(apps, schema_editor) -> None:
    """Purpose:  Copy each supplier's standard clauses into its 46A documents list.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Supplier model as it was at this migration.
    model = apps.get_model("masters", "Supplier")
    # Rows with clauses and an empty 46A list only, so a second run changes nothing.
    rows = model.objects.exclude(standard_clauses="").filter(documents_46a="")
    # Copy row by row.
    for row in rows:
        # Same text, one entry per line.
        row.documents_46a = row.standard_clauses
        # Save this column only.
        row.save(update_fields=["documents_46a"])


class Migration(migrations.Migration):
    """Register the copy step."""

    # Runs after the two list columns exist.
    dependencies = [("masters", "0008_supplier_lists_bank_text_auto")]
    # Forward step; backward leaves the lists as they are.
    operations = [migrations.RunPython(copy_clauses, migrations.RunPython.noop)]
