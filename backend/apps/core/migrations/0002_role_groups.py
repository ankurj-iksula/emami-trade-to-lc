"""Module: core / role groups migration.
Creates one Django group per application role, so an admin assigns roles by group.
Scope: SOW steps 1-6 (role-based access)
"""

from django.db import migrations

# Role names; must match apps.core.roles.Role values.
ROLE_NAMES = ["Trade", "Treasury", "Import/Export", "Finance", "Audit"]


def create_role_groups(apps, schema_editor) -> None:
    """Purpose:  Create the five role groups if they do not exist yet.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - roles exist as fixed groups only.
    Scope:    SOW steps 1-6
    """
    # Group model as it was at this migration.
    group_model = apps.get_model("auth", "Group")
    # One group per role; running twice changes nothing.
    for name in ROLE_NAMES:
        # Create only when missing.
        group_model.objects.get_or_create(name=name)


def remove_role_groups(apps, schema_editor) -> None:
    """Purpose:  Remove the five role groups when the migration is rolled back.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-6
    """
    # Group model as it was at this migration.
    group_model = apps.get_model("auth", "Group")
    # Delete only the role groups.
    group_model.objects.filter(name__in=ROLE_NAMES).delete()


class Migration(migrations.Migration):
    """Purpose:  Register the role group step with Django's migration runner.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-6
    """

    # Runs after the audit table and the auth tables.
    dependencies = [("core", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    # Forward and backward steps.
    operations = [migrations.RunPython(create_role_groups, remove_role_groups)]
