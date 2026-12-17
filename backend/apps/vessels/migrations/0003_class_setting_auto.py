# Admin setting for Emami's approved class societies. It starts empty: empty means the class line
# is checked by hand (default Q8). Existing values are kept.

from django.db import migrations

# Key, starting value, description.
CLASS_SETTING = (
    "approved_class_societies",
    "",
    "Approved class societies, separated by commas. Empty: the class of every vessel is checked by hand.",
)


def add_setting(apps, schema_editor):
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # Create only when missing.
    key, value, description = CLASS_SETTING
    # Existing values are kept.
    model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):

    dependencies = [("vessels", "0002_step3_auto"), ("masters", "0002_app_setting_auto")]

    operations = [migrations.RunPython(add_setting, migrations.RunPython.noop)]
