"""Module: core / user names.
The one place that says how a user is named on a screen, in a report or in a history line.
Scope: BRD S4-A08 (audit trail)
"""


def display_name(user, nobody: str | None = None) -> str | None:
    """Purpose:  The name to show for a user.
    Inputs:   user - a user or None; nobody - what to show when there is no user.
    Output:   the full name, else the user name, else nobody.
    Errors:   none.
    Security: never the email address.
    Scope:    BRD S4-A08
    """
    # No user.
    if user is None:
        # Given word or None.
        return nobody
    # Best name.
    return user.get_full_name() or user.get_username()
