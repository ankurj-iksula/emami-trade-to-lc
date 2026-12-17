"""Module: masters / mailbox setting keys migration.
Creates the confidence thresholds the review screens use and the "last mailbox check" time.
The starting thresholds are a working default recorded in docs/OPEN_QUESTIONS.md; admin changes them.
Scope: SOW steps 1-5 (review of extracted fields), P-M14 (single mailbox)
"""

from django.db import migrations

# Key, starting value, description.
SETTINGS = [
    ("confidence_high", "90", "Fields read with at least this confidence (percent) are marked checked."),
    ("confidence_medium", "80", "Fields below this confidence (percent) are shown as low confidence."),
    ("mailbox_last_sync", "", "Time of the last mailbox check. Set by the system."),
]


def add_settings(apps, schema_editor) -> None:
    """Purpose:  Create the setting keys if they do not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # One row per key; existing values are kept.
    for key, value, description in SETTINGS:
        # Create only when missing.
        model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):
    """Register the mailbox setting keys step."""

    # Runs after the earlier keys.
    dependencies = [("masters", "0003_setting_keys")]
    # Forward step; backward leaves the rows.
    operations = [migrations.RunPython(add_settings, migrations.RunPython.noop)]
