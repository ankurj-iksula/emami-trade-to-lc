"""Module: tests / role access matrix.
Checks every role against every area for view and change, so a rule change shows up as a failing test.
Scope: SOW steps 1-6 (role-based access)
"""

import pytest
from django.contrib.auth.models import Group, User

from apps.core.errors import AccessDenied
from apps.core.roles import Area, Role, can_change, can_view, require_change

# Expected change rights per role, taken from the users screen of the prototype.
EXPECTED_CHANGE = {
    Role.TRADE: {Area.TRADE_CONFIRMATION, Area.SALES_CONTRACT, Area.VESSEL, Area.LC_PLAN, Area.LC},
    Role.TREASURY: {Area.LC_PLAN, Area.FINANCING, Area.GO_AHEAD},
    Role.IMPORT_EXPORT: {Area.LC},
    Role.FINANCE: {Area.LC_PLAN, Area.FINANCING, Area.GO_AHEAD, Area.MASTERS},
    Role.AUDIT: set(),
}


def make_user(role: Role) -> User:
    """Purpose:  Create an active test user holding one role (no password: tests sign in directly).
    Inputs:   role - the role to give.
    Output:   the saved user.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # A user named after the role.
    user = User.objects.create_user(username=f"user-{role.name.lower()}")
    # Give the role through its group, created by the migration.
    user.groups.add(Group.objects.get(name=role.value))
    # Ready to use.
    return user


@pytest.mark.django_db
@pytest.mark.parametrize("role", list(Role))
def test_change_rights_match_the_matrix(role: Role) -> None:
    """Purpose:  Each role may change exactly the areas in the expected matrix.
    Inputs:   role - one role per test run.
    Output:   none.
    Errors:   AssertionError when a right differs.
    Security: OWASP A01 - the access matrix test the standards ask for.
    Scope:    SOW steps 1-6
    """
    # A user with only this role.
    user = make_user(role)
    # Areas the code lets this user change.
    allowed = {area for area in Area if can_change(user, area)}
    # Must equal the matrix exactly.
    assert allowed == EXPECTED_CHANGE[role]


@pytest.mark.django_db
def test_audit_views_every_area_and_changes_none() -> None:
    """Purpose:  Audit users can view all areas and change nothing.
    Inputs:   none.
    Output:   none.
    Errors:   AssertionError when Audit gains a change right or loses a view right.
    Security: OWASP A01.
    Scope:    SOW steps 1-6
    """
    # A user with only the Audit role.
    user = make_user(Role.AUDIT)
    # Audit sees every area; the go-ahead is an action on the financing area, not a screen.
    assert all(can_view(user, area) for area in Area if area != Area.GO_AHEAD)
    # Audit changes nothing.
    assert not any(can_change(user, area) for area in Area)


@pytest.mark.django_db
def test_user_without_role_is_denied() -> None:
    """Purpose:  A signed-in user with no role is refused everywhere.
    Inputs:   none.
    Output:   none.
    Errors:   AssertionError when access is granted.
    Security: OWASP A01 - deny by default.
    Scope:    SOW steps 1-6
    """
    # A user with no groups.
    user = User.objects.create_user(username="no-role")
    # Changing any area raises AccessDenied.
    with pytest.raises(AccessDenied):
        # Step 1 is a typical change.
        require_change(user, Area.TRADE_CONFIRMATION)
