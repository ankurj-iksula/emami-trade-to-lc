"""Module: masters / sort the copied supplier clauses into 46A and 47A.
Step 0009 copied the whole clause text into the 46A list. Lines marked 47A and lines with no mark are
additional conditions, so they belong in the 47A list, as in apps/masters/clauses.py. Only suppliers
nobody changed since the copy are sorted.
Scope: SOW step 5 (supplier-specific standard clauses); default Q-S5-A05-2
"""

from django.db import migrations
from django.db.models import F

from apps.masters.clauses import entries, split_clauses


def sort_clauses(apps, schema_editor) -> None:
    """Purpose:  Put the copied clause lines of each supplier into their own list, without the mark.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-A05-2
    """
    # Supplier model as it was at this migration.
    model = apps.get_model("masters", "Supplier")
    # Still exactly as copied, with no 47A list of their own.
    rows = model.objects.exclude(standard_clauses="").filter(
        documents_46a=F("standard_clauses"), conditions_47a=""
    )
    # Row by row.
    for row in rows:
        # Lines of each field.
        found = split_clauses(entries(row.standard_clauses))
        # One entry per line.
        row.documents_46a, row.conditions_47a = "\n".join(found["46A"]), "\n".join(found["47A"])
        # These columns only.
        row.save(update_fields=["documents_46a", "conditions_47a"])


class Migration(migrations.Migration):
    """Register the sort step."""

    # After the last change of the masters.
    dependencies = [("masters", "0013_port_isps_unknown_auto")]
    # Backward leaves the lists as they are.
    operations = [migrations.RunPython(sort_clauses, migrations.RunPython.noop)]
