"""Module: masters / RFQ setting keys migration.
Creates the reference rates offered for a bank quote and the copy address of RFQ emails. Both were
fixed in the screens before; an admin changes them now.
Scope: D27 (every business value is an admin setting); SOW step 4
"""

from django.db import migrations

# Key, starting value, description.
SETTINGS = [
    (
        "reference_rates",
        "LIBOR, SOFR, Term-SOFR",
        "Reference rates offered for a bank quote, separated by commas. Empty: typed by hand.",
    ),
    ("rfq_cc", "", "Address that gets a copy of every RFQ email. Empty: no copy."),
]


def add_settings(apps, schema_editor) -> None:
    """Purpose:  Create the setting keys if they do not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # One row per key; existing values are kept.
    for key, value, description in SETTINGS:
        # Create only when missing.
        model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):
    """Register the RFQ setting keys step."""

    # Runs after the clause copy.
    dependencies = [("masters", "0009_copy_clauses_auto")]
    # Forward step; backward leaves the rows.
    operations = [migrations.RunPython(add_settings, migrations.RunPython.noop)]
