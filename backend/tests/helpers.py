"""Module: tests / shared helpers.
Plain functions several test modules use.
Scope: tooling
"""

from rest_framework.test import APIClient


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
