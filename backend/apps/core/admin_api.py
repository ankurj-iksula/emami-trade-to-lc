"""Module: core / users and role matrix API.
Lists and saves application users (roles are Django groups of the same name) and shows the role
matrix that apps/core/roles.py defines. The matrix is code, so changing it at runtime is refused.
Scope: proposal admin screens (users and roles); API_CONTRACT GET/PUT /users, GET/PUT /roles
"""

import re

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import record_action
from apps.core.errors import AccessDenied, InvalidTransition, NotFound, ValidationFailed
from apps.core.names import display_name
from apps.core.roles import Role
from apps.core.views import AREA_NAMES, require_admin, role_matrix

# Form of a work address; its domain is checked against the company domain.
EMAIL_RULE = re.compile(r"^[^@\s]+@[^@\s]+$")
# Longest display name kept.
NAME_MAX = 150
# Role text meaning "no role".
NO_ROLE = {"", "No role"}
# Access values of the matrix.
ACCESS_VALUES = ("edit", "view", "none")


def user_view(user: User) -> dict:
    """Purpose:  One user in the User shape.
    Inputs:   user - the Django user with groups prefetched.
    Output:   {id, name, email, role, title, last, active}.
    Errors:   none.
    Security: no password or session data is sent.
    Scope:    admin users screen
    """
    # Role names the user holds, in a stable order.
    roles = sorted(group.name for group in user.groups.all() if group.name in set(Role))
    # Screen shape; the title is not stored, so it stays empty.
    return {
        "id": str(user.pk),
        "name": display_name(user),
        "email": user.email,
        "role": ", ".join(roles) or "No role",
        "title": "",
        "last": last_seen(user),
        "active": user.is_active,
    }


def last_seen(user: User) -> str:
    """Purpose:  When a user last signed in, as ISO text, or "" when never.
    Inputs:   user - the user.
    Output:   the time text.
    Errors:   none.
    Security: none.
    Scope:    contract users()
    """
    # Never signed in: empty.
    return "" if user.last_login is None else user.last_login.isoformat(timespec="minutes")


@api_view(["GET"])
def user_list(request: Request) -> Response:
    """Purpose:  List every application user.
    Inputs:   request - GET.
    Output:   list of User dicts.
    Errors:   AccessDenied for non-admins.
    Security: OWASP A01 - administrators only.
    Scope:    API_CONTRACT GET /users
    """
    # Admin only.
    require_admin(request.user)
    # Users with groups in one extra query.
    users = User.objects.prefetch_related("groups").order_by("username")
    # Screen shape.
    return Response([user_view(user) for user in users])


def clean_user(body) -> dict:
    """Purpose:  Check the body of a user save.
    Inputs:   body - the request body.
    Output:   {"email", "name", "roles", "active"}.
    Errors:   ValidationFailed for a wrong address, an unknown role or a missing active flag.
    Security: OWASP A03 - fixed role names only; address domain enforced on the server.
    Scope:    API_CONTRACT PUT /users (email must end in the company domain)
    """
    # Object body with text values.
    data = body if isinstance(body, dict) else {}
    # Address in lower case.
    email = str(data.get("email", "")).strip().lower()
    # Company addresses only (COMPANY_MAIL_DOMAIN, a server setting).
    domain = "@" + settings.COMPANY_MAIL_DOMAIN.lower()
    # Right form and domain.
    if not (EMAIL_RULE.match(email) and email.endswith(domain)):
        # Plain message.
        raise ValidationFailed(code="USER_EMAIL", message=f"Use an {domain} address.")
    # Active must be a true or false value.
    if not isinstance(data.get("active"), bool):
        # Plain message.
        raise ValidationFailed(code="USER_ACTIVE", message="Say whether the user is active.")
    # Checked values.
    return {"email": email, "name": str(data.get("name", ""))[:NAME_MAX].strip(), "roles": roles_in(data)}


def roles_in(data: dict) -> list[str]:
    """Purpose:  Read the role names of a user save.
    Inputs:   data - the body; "role" is one role name or several joined by commas.
    Output:   the role names.
    Errors:   ValidationFailed for a name that is not a role.
    Security: OWASP A03 - only the five fixed role names are accepted.
    Scope:    admin users screen
    """
    # Text of the role field.
    text = str(data.get("role", "")).strip()
    # Names, without the "no role" text.
    names = [] if text in NO_ROLE else [name.strip() for name in text.split(",")]
    # Every name must be a role.
    if any(name not in set(Role) for name in names):
        # Plain message.
        raise ValidationFailed(code="USER_ROLE", message="Choose a role from the list.")
    # Checked names.
    return names


def target_user(pk: str, actor) -> User | None:
    """Purpose:  Find the user a save changes; None means a new user.
    Inputs:   pk - id from the path; actor - the admin saving.
    Output:   the existing user, or None when the id is not a number (a new user's screen id).
    Errors:   NotFound for a number that is not a user; AccessDenied when a non-superuser edits a
              superuser.
    Security: OWASP A01 - only a superuser changes a superuser.
    Scope:    API_CONTRACT PUT /users ("a new user has an id the server replaces")
    """
    # Screen ids of new users are not numbers.
    if not pk.isdigit():
        # New user.
        return None
    # Existing user or 404.
    user = User.objects.filter(pk=int(pk)).first()
    # Unknown number.
    if user is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Superusers are changed by superusers only.
    if user.is_superuser and not actor.is_superuser:
        # Refuse.
        raise AccessDenied(code="ADMIN_DENIED", message="You do not have access to change this.")
    # Found.
    return user


@api_view(["PUT"])
def user_save(request: Request, pk: str) -> Response:
    """Purpose:  Create or change one user: name, address, roles and active flag.
    Inputs:   request - PUT with a User body; pk - user id, or a screen id for a new user.
    Output:   the saved User dict.
    Errors:   AccessDenied, ValidationFailed, NotFound, InvalidTransition (own account switched off).
    Security: OWASP A01 admin only; an admin cannot switch off their own account or change their own
              roles (separation of duties); A09 audited.
    Scope:    API_CONTRACT PUT /users
    """
    # Admin only.
    require_admin(request.user)
    # Checked values and the user to change.
    values, user = clean_user(request.data), target_user(pk, request.user)
    # Own account: no lock-out and no new roles.
    if user == request.user:
        # Refused when it would change either.
        check_own_account(user, values, bool(request.data.get("active")))
    # One address per user.
    if User.objects.filter(email__iexact=values["email"]).exclude(pk=getattr(user, "pk", None)).exists():
        # Plain message.
        raise ValidationFailed(code="USER_EMAIL_TAKEN", message="Another user already has this address.")
    # Save and audit together.
    with transaction.atomic():
        # Saved user.
        user = store_user(user or User(username=values["email"]), values, request.data["active"])
        # Audit row.
        record_action(request.user, "USER_SAVED", user, f"Saved user {user.email}: {user_view(user)['role']}")
    # Screen shape.
    return Response(user_view(user))


def check_own_account(user: User, values: dict, active: bool) -> None:
    """Purpose:  Refuse changes an admin may not make to their own account.
    Inputs:   user - the admin's own user; values - from clean_user; active - the new flag.
    Output:   none.
    Errors:   InvalidTransition when the account would be switched off or its roles would change.
    Security: OWASP A01 - nobody grants themselves a role; another admin or a superuser must do it.
    Scope:    admin users screen
    """
    # Never switched off.
    if not active:
        # Plain message.
        raise InvalidTransition(code="USER_SELF", message="You cannot switch off your own account.")
    # Roles held now.
    held = set(user.groups.filter(name__in=list(Role)).values_list("name", flat=True))
    # Roles stay as they are, unless a superuser acts.
    if set(values["roles"]) != held and not user.is_superuser:
        # Plain message.
        raise InvalidTransition(code="USER_SELF_ROLES", message="Another admin must change your own roles.")


def store_user(user: User, values: dict, active: bool) -> User:
    """Purpose:  Write the checked values onto a user and set its role groups.
    Inputs:   user - new or existing user; values - from clean_user; active - flag.
    Output:   the saved user.
    Errors:   none beyond database errors.
    Security: only role groups are replaced; other groups stay.
    Scope:    admin users screen
    """
    # First word and the rest of the name.
    first, _, last = values["name"].partition(" ")
    # Plain fields.
    user.email, user.first_name, user.last_name, user.is_active = values["email"], first, last, active
    # New users sign in through Microsoft 365 only.
    if user.pk is None:
        # No local password.
        user.set_unusable_password()
    # Save the row.
    user.save()
    # Role groups off, then the chosen ones on.
    user.groups.remove(*Group.objects.filter(name__in=list(Role)))
    # Chosen roles.
    user.groups.add(*Group.objects.filter(name__in=values["roles"]))
    # Saved user.
    return user


@api_view(["GET", "PUT"])
def roles_view(request: Request) -> Response:
    """Purpose:  Show the role matrix; a change of one cell is refused because the rules are code.
    Inputs:   request - GET, or PUT {area, role, access} with matrix indexes.
    Output:   the RoleMatrix dict.
    Errors:   AccessDenied; ValidationFailed for bad indexes; InvalidTransition (409) for any change.
    Security: OWASP A01 - roles.py is the single rule source; it is not changed at runtime.
    Scope:    API_CONTRACT GET/PUT /roles
    """
    # Viewing the matrix is part of the admin users screen.
    require_admin(request.user)
    # Reading.
    if request.method == "GET":
        # Matrix.
        return Response(role_matrix())
    # Check the cell first, so a wrong body gets a clear answer.
    check_cell(request.data)
    # The rules are fixed in code in this version.
    raise InvalidTransition(
        code="ROLES_FIXED",
        message="Access rules are fixed in this version. Ask the support team to change them.",
    )


def check_cell(body) -> None:
    """Purpose:  Check a role matrix cell change.
    Inputs:   body - {area, role, access}.
    Output:   none.
    Errors:   ValidationFailed for an index out of range or an unknown access value.
    Security: OWASP A03 - whole numbers in range and a fixed access list only.
    Scope:    API_CONTRACT PUT /roles
    """
    # Object body.
    data = body if isinstance(body, dict) else {}
    # Matrix sizes.
    sizes = (("area", len(AREA_NAMES)), ("role", len(Role)))
    # Indexes inside the matrix.
    indexes_ok = all(is_index(data.get(key), size) for key, size in sizes)
    # Both indexes and the access value.
    if not (indexes_ok and data.get("access") in ACCESS_VALUES):
        # Plain message.
        raise ValidationFailed(code="ROLES_CELL", message="Choose an area, a role and edit, view or none.")


def is_index(value, size: int) -> bool:
    """Purpose:  Say whether a value is a whole number index into a list of a given size.
    Inputs:   value - from the body; size - list length.
    Output:   True when 0 <= value < size.
    Errors:   none.
    Security: booleans are not numbers here.
    Scope:    API_CONTRACT PUT /roles
    """
    # Whole number, not a boolean, in range.
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < size
