"""Module: masters / business setting keys migration.
Creates the setting keys the rules read. Limits start empty: Emami fills them on the admin page,
and until then the related compliance check shows "Needs check". The RFQ template starts with a
plain wording that Emami replaces with its own.
Scope: SOW step 3 (compliance limits), step 4 (RFQ template configured by client)
"""

from django.db import migrations

# Key, starting value, description.
SETTINGS = [
    (
        "vessel_max_age_years",
        "",
        "Oldest vessel age accepted without a flag, in years. Empty: age is checked by hand.",
    ),
    (
        "sire_max_age_months",
        "",
        "Oldest SIRE inspection accepted, in months. Empty: SIRE date is checked by hand.",
    ),
    (
        "drydock_max_age_months",
        "",
        "Oldest drydock accepted, in months. Empty: drydock date is checked by hand.",
    ),
    (
        "rfq_subject_template",
        "Request for financing quotation - {contract_ref} - {quantity_mt} MT {commodity}",
        "Subject of the RFQ email. Fields: {contract_ref} {bank} {quantity_mt} {amount} "
        "{currency} {commodity} {supplier} {shipment_to}.",
    ),
    (
        "rfq_body_template",
        "Dear {bank} team,\n\nPlease quote financing for the LC below.\n\nContract: {contract_ref}\n"
        "Supplier: {supplier}\nCommodity: {commodity}\nQuantity: {quantity_mt} MT\n"
        "LC amount: {currency} {amount}\nLatest shipment: {shipment_to}\n\n"
        "Please reply with the funding code, confirmation cost, tenor, margin, "
        "reference rate and quote validity.\n\nRegards,\nTreasury, Emami",
        "Body of the RFQ email. Same fields as the subject.",
    ),
]


def add_settings(apps, schema_editor) -> None:
    """Purpose:  Create the setting keys if they do not exist.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 3-4
    """
    # Setting model as it was at this migration.
    model = apps.get_model("masters", "AppSetting")
    # One row per key; existing values are kept.
    for key, value, description in SETTINGS:
        # Create only when missing.
        model.objects.get_or_create(key=key, defaults={"value": value, "description": description})


class Migration(migrations.Migration):
    """Register the setting keys step."""

    # Runs after the table exists.
    dependencies = [("masters", "0002_app_setting_auto")]
    # Forward step; backward leaves the rows.
    operations = [migrations.RunPython(add_settings, migrations.RunPython.noop)]
