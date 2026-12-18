"""Module: masters / clear the RFQ wording the build invented.
A new installation starts with an empty RFQ subject and text. A text an administrator saved is kept:
only a value that still equals the seeded wording is cleared.
Scope: SOW step 4, BRD S4-M01; default Q-S4-M01-1
"""

from importlib import import_module

from django.db import migrations

# The seeded texts, read from the migration that added them.
SEEDED = import_module("apps.masters.migrations.0003_setting_keys").SETTINGS


def clear_seeded(apps, schema_editor) -> None:
    """Purpose:  Empty the RFQ subject and text where they still hold the seeded wording.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M01-1
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # Seeded settings.
    for key, value, _description in SEEDED:
        # The RFQ subject and text only.
        if key.startswith("rfq_"):
            # An edited text does not match and stays.
            model.objects.filter(key=key, value=value).update(value="")


class Migration(migrations.Migration):
    """Register the clearing step."""

    # Runs after the RFQ setting keys.
    dependencies = [("masters", "0010_rfq_settings_auto")]
    # Forward step; backward leaves the texts empty.
    operations = [migrations.RunPython(clear_seeded, migrations.RunPython.noop)]
