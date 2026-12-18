"""Module: masters / migration: wording of the quote request to the banks.
Finance asks the banks from the system (D35), so a new installation needs a text. A text that an administrator
saved stays. The wording follows Emami's own request and can be changed in the email templates.
Scope: decisions D35, D43; BRD S4-M01
"""

from django.db import migrations

# The fields an administrator can use.
FIELDS = "Fields: {contract_ref} {bank} {supplier} {commodity} {shipment_to} {lines} {parts}."
# Key, first text and description.
ROWS = (
    (
        "rfq_subject_template",
        "Request for quote: contract {contract_ref}, {supplier}",
        f"Subject of the quote request to a bank. {FIELDS}",
    ),
    (
        "rfq_body_template",
        "Dear {bank} team,\n\nPlease send your quote for: {parts}.\n\n{lines}\n\n"
        "Please reply to this email with the rate for each part and until when the quote is valid.\n\n"
        "Regards,\nTreasury\n",
        f"Text of the quote request to a bank. {FIELDS}",
    ),
)


def fill_rows(apps, schema_editor) -> None:
    """Purpose:  Fill an empty text and name the fields of today.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # Each text.
    for key, value, description in ROWS:
        # Present with its new fields.
        row, _made = model.objects.update_or_create(key=key, defaults={"description": description})
        # Nothing written yet.
        if not row.value.strip():
            # First wording.
            model.objects.filter(pk=row.pk).update(value=value)
        # The texts of single banks have the same fields.
        ending = key.removeprefix("rfq")
        # Their rows.
        model.objects.filter(key__startswith="rfq_bank_", key__endswith=ending).update(description=description)


class Migration(migrations.Migration):
    """Register the step."""

    # After the limits.
    dependencies = [("masters", "0017_no_bank_limit_auto")]
    # Backward leaves the texts.
    operations = [migrations.RunPython(fill_rows, migrations.RunPython.noop)]
