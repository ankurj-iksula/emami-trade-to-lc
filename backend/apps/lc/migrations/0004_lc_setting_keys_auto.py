"""Module: lc / LC setting keys migration.
Creates the two setting keys Step 5 reads. Both start empty: Emami fills them on the admin page.
Until the applicant is filled, field 50 is empty and the draft cannot be submitted; until the OGL
list is filled, the user types the OGL status.
Scope: SOW step 5; BRD S5-F04, S5-F18; default Q-S5-F18-1
"""

from django.db import migrations

# Key, starting value, description.
SETTINGS = [
    (
        "lc_applicant",
        "",
        "Applicant name and address for field 50 of every LC application. Empty: typed on each draft.",
    ),
    (
        "lc_ogl_statuses",
        "",
        "OGL statuses the user may choose, separated by commas. Empty: the user types the status.",
    ),
]


def add_settings(apps, schema_editor) -> None:
    """Purpose:  Create the LC setting keys if they do not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # One row per key; existing values are kept.
    for key, value, description in SETTINGS:
        # Create only when missing.
        model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):
    """Register the LC setting keys step."""

    # Runs after the setting table and the LC schema exist.
    dependencies = [("masters", "0003_setting_keys"), ("lc", "0003_lc_packs_auto")]
    # Forward step; backward leaves the rows.
    operations = [migrations.RunPython(add_settings, migrations.RunPython.noop)]
