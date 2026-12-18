"""Module: masters / migration: wording of the quote request to finance.
Adds the email template that the system fills and sends to finance. An administrator can change it.
Scope: decision D34
"""

from django.db import migrations

# Key, first text and description; the description lists the fields that can be used.
ROWS = (
    (
        "quote_request_subject_template",
        "Funding quote needed: contract {contract}, {supplier}",
        "Subject of the quote request to finance. Fields: {contract}, {supplier}, {lines}.",
    ),
    (
        "quote_request_body_template",
        "Please send the funding quote for contract {contract}.\n\n{lines}\n\n"
        "Reply to this email and fill in the last four lines for each LC. "
        "Leave out a part that is not needed.\n",
        "Text of the quote request to finance. Fields: {contract}, {supplier}, {lines}.",
    ),
)


def add_rows(apps, schema_editor) -> None:
    """Purpose:  Add the two texts when they do not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # Each text.
    for key, value, description in ROWS:
        # An existing text stays.
        model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):
    """Register the step."""

    # After the limit change.
    dependencies = [("masters", "0015_limit_in_crore_auto")]
    # Backward leaves the texts.
    operations = [migrations.RunPython(add_rows, migrations.RunPython.noop)]
