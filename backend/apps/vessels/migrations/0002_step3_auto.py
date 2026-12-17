# Step 3 nomination and timeline changes (written to match makemigrations output while other apps
# were mid-edit).

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("vessels", "0001_initial"),
        ("trades", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.DeleteModel(name="ComplianceCheck"),
        migrations.AlterModelOptions(name="vesselnomination", options={"ordering": ["-created_at", "-id"]}),
        migrations.AlterModelOptions(name="vesselevent", options={"ordering": ["id"]}),
        migrations.AlterField(
            model_name="vesselnomination",
            name="trade",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="nominations",
                to="trades.trade",
            ),
        ),
        migrations.AlterField(
            model_name="vesselnomination",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "Pending approval"),
                    ("approved", "Approved"),
                    ("rejected", "Not accepted"),
                    ("replaced", "Substituted"),
                ],
                db_index=True,
                default="pending",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="reference",
            field=models.CharField(blank=True, db_index=True, max_length=80),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="link_confirmed",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="acks",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="decided_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="decided_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="decision_reason",
            field=models.CharField(blank=True, max_length=300),
        ),
        migrations.AddField(
            model_name="vesselnomination",
            name="voyage_closed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="vesselevent",
            name="kind",
            field=models.CharField(
                choices=[
                    ("nomination", "Nomination"),
                    ("eta", "ETA update"),
                    ("etd", "ETD update"),
                    ("loading", "Loading update"),
                    ("discharge", "Discharge update"),
                    ("portchange", "Port change"),
                    ("other", "Vessel update"),
                ],
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="vesselevent",
            name="accepted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
