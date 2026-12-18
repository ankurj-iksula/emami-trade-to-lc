"""Module: plan / migration: who changed an LC line last.
Scope: decision D32
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    """Add the name of the last editor."""

    # After the first tables.
    dependencies = [("plan", "0001_lc_plan_auto")]
    # One column.
    operations = [
        migrations.AddField(
            model_name="lcline",
            name="changed_by",
            field=models.CharField(blank=True, max_length=120),
        ),
    ]
