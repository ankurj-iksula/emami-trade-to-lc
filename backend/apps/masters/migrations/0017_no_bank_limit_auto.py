"""Module: masters / migration: bank limits are not kept in this system.
Scope: decision D40
"""

from django.db import migrations


class Migration(migrations.Migration):
    """Remove the limit of a bank."""

    # After the wording of the quote request.
    dependencies = [("masters", "0016_quote_request_auto")]
    # One column.
    operations = [migrations.RemoveField(model_name="bank", name="limit_cr")]
