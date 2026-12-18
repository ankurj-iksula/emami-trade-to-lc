"""Module: vessels / link older timeline events to the reading they were made from.
Events made before the reading column existed have only their email. Without the reading, unlinking
the email would leave its event, and its date or quantity, on the vessel.
Scope: default Q-S3-A06-1
"""

from django.db import migrations


def link_readings(apps, schema_editor) -> None:
    """Purpose:  Give each event without a reading the newest vessel update reading of its email.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-A06-1
    """
    # Events of follow-up emails; the nomination entry has no reading by design.
    events = apps.get_model("vessels", "VesselEvent").objects.filter(
        extraction=None, source_email__isnull=False
    )
    # Readings as they are at this migration.
    readings = apps.get_model("extraction", "Extraction").objects.filter(kind="vessel_update")
    # One by one.
    for event in events.exclude(kind="nomination"):
        # Newest reading of the email, if it has one.
        event.extraction = readings.filter(email_id=event.source_email_id).order_by("-pk").first()
        # This column only.
        event.save(update_fields=["extraction"])


class Migration(migrations.Migration):
    """Register the link step."""

    # After the column and the newest vessel change.
    dependencies = [("vessels", "0006_kept_and_taken_off_auto"), ("extraction", "0002_body_value_auto")]
    # Backward leaves the links.
    operations = [migrations.RunPython(link_readings, migrations.RunPython.noop)]
