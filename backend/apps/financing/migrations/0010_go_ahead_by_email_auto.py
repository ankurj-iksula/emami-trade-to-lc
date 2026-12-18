"""Module: financing / migration: go-ahead by email, for the terms it was given for.
Scope: decisions D41, D42, D43
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Add what a person must check, and the terms of the go-ahead in place of one value."""

    # After the LC lines.
    dependencies = [
        ("financing", "0009_lc_lines_auto"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    # The old value was never in use outside of development.
    operations = [
        migrations.RemoveField(model_name="fundingquote", name="go_ahead_value"),
        migrations.AddField("fundingquote", "valid_confidence", models.PositiveSmallIntegerField(default=100)),
        migrations.AddField("fundingquote", "doubts", models.JSONField(blank=True, default=list)),
        migrations.AddField("fundingquote", "go_ahead_by_email", models.BooleanField(default=False)),
        migrations.AddField("fundingquote", "go_ahead_terms", models.JSONField(blank=True, default=dict)),
        migrations.AddField(
            "fundingquote",
            "final_by",
            models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
