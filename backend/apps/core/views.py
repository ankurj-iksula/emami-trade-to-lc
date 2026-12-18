"""Module: core / health, profile and audit endpoints.
Health check for Azure Container Apps, the signed-in user's roles for the screens, the admin rule
every admin endpoint uses, and the audit log list.
Scope: infra; BRD S6-F17 (audit trail), proposal admin screens
"""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.errors import AccessDenied
from apps.core.models import AuditEntry
from apps.core.names import display_name
from apps.core.roles import (
    CHANGE_RULES,
    VIEW_RULES,
    Area,
    Role,
    can_change,
    can_view,
    has_live_session,
    roles_of,
)

# Most audit rows the audit list returns.
AUDIT_LIMIT = 500
# Screen access areas (frontend Area) and the rule areas each one follows in roles.py; the mailbox
# belongs to step 1 (roles.py), and "trade" covers steps 1 and 2.
FRONT_AREAS = {
    "mailbox": (Area.TRADE_CONFIRMATION,),
    "trade": (Area.TRADE_CONFIRMATION, Area.SALES_CONTRACT),
    "vessel": (Area.VESSEL,),
    "financing": (Area.FINANCING,),
    "lc": (Area.LC,),
    "mis": (Area.MIS,),
    "admin": (Area.MASTERS,),
}
# Plain names of the screen areas, in matrix order.
AREA_NAMES = {
    "mailbox": "Mailbox and document review",
    "trade": "Step 1 and 2: trade confirmation and contract",
    "vessel": "Step 3: vessel and compliance",
    "financing": "Step 4: bank allocation and RFQ",
    "lc": "Step 5: LC application and email to bank",
    "mis": "MIS reports and Excel export",
    "admin": "Admin: masters, templates and rules",
}


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    """Purpose:  Tell the hosting platform that the web app is up.
    Inputs:   request - the HTTP request.
    Output:   {"status": "ok"}.
    Errors:   none.
    Security: open on purpose; returns no data.
    Scope:    infra
    """
    # A fixed answer; no database call so it stays cheap.
    return Response({"status": "ok"})


def initials_of(name: str) -> str:
    """Purpose:  Two-letter initials for the avatar.
    Inputs:   name - full name or user name.
    Output:   up to two capital letters.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # First letter of the first two words.
    return "".join(word[0] for word in name.split()[:2]).upper() or "?"


@api_view(["GET"])
def me(request: Request) -> Response:
    """Purpose:  Tell the screens who is signed in, their role and what each area allows.
    Inputs:   request - the HTTP request of a signed-in user.
    Output:   the Me shape {id (user name), name, role, title, initials, isAdmin, access}, plus the
              view/change flags per rule area ("areas").
    Errors:   none; anonymous users get 401 from the default permission.
    Security: OWASP A01 - flags come from roles.py, the single rule source. Screens only hide
              buttons; the API enforces every rule again.
    Scope:    SOW steps 1-6
    """
    # The signed-in user.
    user = request.user
    # Display name.
    name = display_name(user)
    # Role names, sorted for a stable answer.
    roles = sorted(role.value for role in roles_of(user))
    # Screen shape.
    return Response(
        {
            "name": name,
            "role": ", ".join(roles) or "No role",
            "title": next(iter(roles), ""),
            "initials": initials_of(name),
            "isAdmin": is_admin(user),
            "id": user.get_username(),
            "access": {key: access_for(user, key) for key in FRONT_AREAS},
            "areas": area_flags(user),
        }
    )


def access_for(user, key: str) -> str:
    """Purpose:  What one user may do in one screen area: "edit", "view" or "none".
    Inputs:   user - the signed-in user; key - frontend area name.
    Output:   the access value.
    Errors:   none.
    Security: OWASP A01 - read from roles.py, the single rule source; admin follows is_admin.
    Scope:    frontend Me.access (Q14)
    """
    # Rule areas behind the screen area.
    areas = FRONT_AREAS[key]
    # Change right on any of them (or admin for the admin area) means edit.
    if may_edit(user, key, areas):
        # Edit.
        return "edit"
    # View right, or nothing.
    return "view" if any(can_view(user, area) for area in areas) else "none"


def may_edit(user, key: str, areas: tuple) -> bool:
    """Purpose:  Say whether a user may change anything in one screen area.
    Inputs:   user - the signed-in user; key - frontend area name; areas - its rule areas.
    Output:   True with the change right on any rule area, or for administrators in the admin area.
    Errors:   none.
    Security: OWASP A01 - rights come from roles.py.
    Scope:    contract me()
    """
    # Change right, or admin for the admin area.
    return any(can_change(user, area) for area in areas) or (key == "admin" and is_admin(user))


def area_flags(user) -> dict:
    """Purpose:  View and change flags of every rule area for one user.
    Inputs:   user - the signed-in user.
    Output:   {area: {"view", "change"}}.
    Errors:   none.
    Security: OWASP A01 - flags come from roles.py, the single rule source.
    Scope:    SOW steps 1-6
    """
    # One entry per area.
    return {area.value: {"view": can_view(user, area), "change": can_change(user, area)} for area in Area}


def is_admin(user) -> bool:
    """Purpose:  Say whether the user is an administrator.
    Inputs:   user - the request user.
    Output:   True for an active superuser or a user who may change master data.
    Errors:   none.
    Security: OWASP A01 - the one admin rule for every admin endpoint and the isAdmin flag.
    Scope:    proposal admin screens (masters, rules, templates, users, settings)
    """
    # Superuser with a live session, or the masters change right.
    return (has_live_session(user) and user.is_superuser) or can_change(user, Area.MASTERS)


def require_admin(user) -> None:
    """Purpose:  Stop the request unless the user is an administrator.
    Inputs:   user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - fail closed.
    Scope:    proposal admin screens
    """
    # Refuse everyone else.
    if not is_admin(user):
        # Same message as the area checks.
        raise AccessDenied(code="ADMIN_DENIED", message="You do not have access to change this.")


def require_admin_view(user) -> None:
    """Purpose:  Stop the request unless the user may view the admin settings.
    Inputs:   user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - administrators and the masters view roles (Audit) only.
    Scope:    proposal admin screens
    """
    # Admins or masters viewers.
    if not (is_admin(user) or can_view(user, Area.MASTERS)):
        # Same message as the area checks.
        raise AccessDenied(code="ADMIN_VIEW_DENIED", message="You do not have access to view this.")


def require_setup_view(user) -> None:
    """Purpose:  Stop the request unless the user may read master data and settings.
    Inputs:   user - the request user.
    Output:   none.
    Errors:   AccessDenied.
    Security: OWASP A01 - any role, or an administrator; the first administrator of a new server has no
              role yet and must be able to fill the masters.
    Scope:    proposal admin screens; D27
    """
    # A role or the admin right.
    if not (roles_of(user) or is_admin(user)):
        # Same message as the area checks.
        raise AccessDenied(code="SETUP_VIEW_DENIED", message="You do not have access to view this.")


def require_audit_view(user) -> None:
    """Purpose:  Refuse users who may not read the audit trail.
    Inputs:   user - the signed-in user.
    Output:   none.
    Errors:   AccessDenied for users who are neither Audit nor administrators.
    Security: OWASP A01 - Audit role and administrators only.
    Scope:    BRD S6-F17
    """
    # Audit role or admin.
    if not (Role.AUDIT in roles_of(user) or is_admin(user)):
        # Refuse.
        raise AccessDenied(code="AUDIT_VIEW_DENIED", message="You do not have access to view this.")


def changed_value(row: AuditEntry) -> dict:
    """Purpose:  The field a row is about, with its value before and after.
    Inputs:   row - the stored audit row.
    Output:   {field, from, to}, or {} when the row is not about one field.
    Errors:   none.
    Security: for the audit log only; never sent with a trade's open history.
    Scope:    BRD S2-A05, S5-A08
    """
    # Not a changed field.
    if not row.field:
        # Nothing to add.
        return {}
    # An empty value is null.
    return {"field": row.field, "from": row.old_value or None, "to": row.new_value or None}


def audit_row(row: AuditEntry) -> dict:
    """Purpose:  One audit row in the AuditEntry shape {t, who, what, ref, field?, from?, to?}.
    Inputs:   row - the stored audit row with its actor.
    Output:   the screen dict.
    Errors:   none.
    Security: OWASP A09 - read only; changed values are shown in this log only.
    Scope:    BRD S6-F17
    """
    # The system acts with no user.
    who = display_name(row.actor, "System")
    # Trade id when the row belongs to a trade, else the record.
    ref = row.trade_ref or f"{row.record_type} {row.record_id}"
    # Screen shape.
    return {
        "t": row.created_at.isoformat(timespec="minutes"),
        "who": who,
        "what": row.note or row.action,
        "ref": ref,
    } | changed_value(row)


@api_view(["GET"])
def audit_list(request: Request) -> Response:
    """Purpose:  The audit log, newest first, for the audit page.
    Inputs:   request - GET.
    Output:   list of AuditEntry dicts (at most 500).
    Errors:   AccessDenied for users who are neither Audit nor administrators.
    Security: OWASP A01 - Audit role and administrators only; A09 read only.
    Scope:    BRD S6-F17; API_CONTRACT GET /audit
    """
    # Audit role or admin.
    require_audit_view(request.user)
    # Newest rows with their actors.
    rows = AuditEntry.objects.select_related("actor").order_by("-created_at", "-pk")[:AUDIT_LIMIT]
    # Screen shape.
    return Response([audit_row(row) for row in rows])


def access_of(areas: tuple[Area, ...], role: Role) -> str:
    """Purpose:  The access one role has to one screen area.
    Inputs:   areas - the rule areas behind the screen area; role - the role.
    Output:   "edit", "view" or "none".
    Errors:   none.
    Security: read from roles.py, the single rule source.
    Scope:    admin users screen (role matrix)
    """
    # Change right on any of them first.
    if any(role in CHANGE_RULES[area] for area in areas):
        # May change.
        return "edit"
    # View only, or nothing.
    return "view" if any(role in VIEW_RULES[area] for area in areas) else "none"


def role_matrix() -> dict:
    """Purpose:  The role matrix in the RoleMatrix shape.
    Inputs:   none.
    Output:   {"roles": [...], "areas": [{"area", "key", "access": [...]}]}.
    Errors:   none.
    Security: read from roles.py.
    Scope:    admin users screen
    """
    # Roles in their fixed order.
    roles = list(Role)
    # One row per screen area, following its rule area.
    areas = [
        {"area": name, "key": key, "access": [access_of(FRONT_AREAS[key], role) for role in roles]}
        for key, name in AREA_NAMES.items()
    ]
    # Screen shape.
    return {"roles": [role.value for role in roles], "areas": areas}
