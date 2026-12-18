"""Module: masters / port code and demurrage limit migration.
Adds the port code to the port master and creates the demurrage limit setting, which starts empty.
Scope: SOW step 3; defaults Q7, Q-S3-F06-1
"""

from django.db import migrations, models

# Key of the new setting and what it does.
KEY, DESCRIPTION = "vessel_max_demurrage_usd", "Highest demurrage in USD per day. Empty: checked by hand."


def add_setting(apps, schema_editor) -> None:
    """Purpose:  Create the demurrage limit if it does not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q7
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # An existing value is kept.
    model.objects.get_or_create(key=KEY, defaults={"value": "", "description": DESCRIPTION})


class Migration(migrations.Migration):
    """Add the port code and the demurrage limit."""

    # Runs after the RFQ settings.
    dependencies = [("masters", "0011_empty_rfq_wording_auto")]
    # New column, then the setting row; backward leaves the row.
    operations = [
        migrations.AddField("port", "code", models.CharField(blank=True, max_length=10)),
        migrations.RunPython(add_setting, migrations.RunPython.noop),
    ]
