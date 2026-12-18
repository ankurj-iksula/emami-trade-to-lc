"""Module: core / limit on failed sign-ins.
Five failed password sign-ins for one user name within 15 minutes lock that name for the rest of the
window. Kept in the database so every server process sees the same count.
Scope: D25; OWASP A07
"""

import logging
from datetime import timedelta

from django.utils import timezone

from apps.core.models import FailedSignIn

# Failures that lock a user name.
LIMIT = 5
# Length of the counting window and of the lock.
WINDOW = timedelta(minutes=15)
# Security log.
log = logging.getLogger("apps.core.signin")


def name_of(text) -> str:
    """Purpose:  The user name in the form the limit counts it.
    Inputs:   text - the user name as typed.
    Output:   trimmed, lower case, at most 150 characters.
    Errors:   none.
    Security: OWASP A03 - length capped.
    Scope:    D25
    """
    # One form per name.
    return str(text or "").strip().lower()[:150]


def is_locked(name: str) -> bool:
    """Purpose:  Say whether a user name has used up its tries in the window.
    Inputs:   name - from name_of.
    Output:   True when locked.
    Errors:   none.
    Security: OWASP A07 - slows password guessing.
    Scope:    D25
    """
    # Recent failures only.
    recent = FailedSignIn.objects.filter(username=name, at__gte=timezone.now() - WINDOW)
    # At the limit.
    return recent.count() >= LIMIT


def record_failure(name: str) -> None:
    """Purpose:  Count one failed sign-in and drop failures older than the window.
    Inputs:   name - from name_of.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - a lock is written to the security log, never the password.
    Scope:    D25
    """
    # Old rows go.
    FailedSignIn.objects.filter(at__lt=timezone.now() - WINDOW).delete()
    # This one.
    FailedSignIn.objects.create(username=name)
    # Log the moment the name locks.
    if is_locked(name):
        # Name only.
        log.warning("Sign-in locked for 15 minutes after %s failures: %s", LIMIT, name)


def clear(name: str) -> None:
    """Purpose:  Forget the failures of a name after a good sign-in.
    Inputs:   name - from name_of.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    D25
    """
    # All of them.
    FailedSignIn.objects.filter(username=name).delete()
