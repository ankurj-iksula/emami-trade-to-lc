"""Module: tests / shared helpers.
Plain functions several test modules use.
Scope: tooling
"""

from rest_framework.test import APIClient

from apps.masters.models import Commodity


def client_for(user) -> APIClient:
    """Purpose:  An API client signed in as a user, or anonymous for None.
    Inputs:   user - User or None.
    Output:   the client.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # New client.
    client = APIClient()
    # Sign in when a user is given.
    if user is not None:
        # Session sign-in.
        client.force_login(user)
    # Client.
    return client


def review_body(field: dict) -> dict:
    """Purpose:  The command that finishes one Step 1 row: choose the commodity, or check the value.
    Inputs:   field - the TcField row.
    Output:   the command body.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # A value read from the TC is checked.
    if field["key"] != "commodityMaster":
        # Agree with it.
        return {"type": "checkField", "key": field["key"]}
    # One record in the master.
    record, _ = Commodity.objects.get_or_create(hs_code="15071000", defaults={"description": "Soybean Oil"})
    # Chosen.
    return {"type": "editField", "key": field["key"], "value": str(record.pk)}
