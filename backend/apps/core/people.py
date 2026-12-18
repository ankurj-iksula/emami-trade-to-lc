"""Module: core / finding the user behind an email address.
Scope: decision D41
"""

from django.contrib.auth import get_user_model

from apps.core.roles import Area, can_change


def person_with(address: str, area: Area):
    """Purpose:  The active user with an email address who may change an area.
    Inputs:   address - of the sender; area - the right needed.
    Output:   the user; None when nobody, or more than one user, has this address, or the right is missing.
    Errors:   none.
    Security: OWASP A01 - an email acts only for a user who could do the same on the screen; the address is
              as reliable as the company's mail protection (docs/DEPLOY.md).
    Scope:    decision D41
    """
    # Same address, without case.
    people = (
        list(get_user_model().objects.filter(email__iexact=address, is_active=True)[:2]) if address else []
    )
    # One person with the right.
    return people[0] if len(people) == 1 and can_change(people[0], area) else None
