"""Module: core / roles and access rules.
The one place that decides which role may view or change which area of the application.
Roles map to Django groups of the same name. Every API view checks access through this file only.
Scope: SOW steps 1-6 (role-based access shown in the users screen of the prototype)
"""

from enum import StrEnum

from apps.core.errors import AccessDenied


class Role(StrEnum):
    """Purpose:  The five user roles of the application.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: OWASP A01 - roles are fixed names, never free text from the user.
    Scope:    SOW steps 1-6
    """

    # Trade team: trade confirmation, contract, vessel, LC application, MIS.
    TRADE = "Trade"
    # Treasury team: financing quotation and MIS.
    TREASURY = "Treasury"
    # Import/Export team: LC application and LC register.
    IMPORT_EXPORT = "Import/Export"
    # Finance: financing quotation, MIS and master data.
    FINANCE = "Finance"
    # Audit: view everything, change nothing.
    AUDIT = "Audit"


class Area(StrEnum):
    """Purpose:  The areas of the application that access rules protect.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-6
    """

    # Step 1 Trade Confirmation and the mail inbox.
    TRADE_CONFIRMATION = "trade_confirmation"
    # Step 2 Sales Contract.
    SALES_CONTRACT = "sales_contract"
    # Step 3 Vessel nomination and compliance.
    VESSEL = "vessel"
    # Step 4 Financing quotation.
    FINANCING = "financing"
    # LC plan and its LC lines.
    LC_PLAN = "lc_plan"
    # LC date, go-ahead of finance and emails to banks.
    GO_AHEAD = "go_ahead"
    # Step 5 LC application and LC register.
    LC = "lc"
    # Step 6 MIS and reports.
    MIS = "mis"
    # Master data pages.
    MASTERS = "masters"


# Which roles may change each area. Audit is never here: Audit only views.
CHANGE_RULES: dict[Area, frozenset[Role]] = {
    Area.TRADE_CONFIRMATION: frozenset({Role.TRADE}),
    Area.SALES_CONTRACT: frozenset({Role.TRADE}),
    Area.VESSEL: frozenset({Role.TRADE}),
    Area.FINANCING: frozenset({Role.TREASURY, Role.FINANCE}),
    Area.LC_PLAN: frozenset({Role.TRADE, Role.TREASURY, Role.FINANCE}),
    Area.GO_AHEAD: frozenset({Role.TREASURY, Role.FINANCE}),
    Area.LC: frozenset({Role.TRADE, Role.IMPORT_EXPORT}),
    Area.MIS: frozenset(),
    Area.MASTERS: frozenset({Role.FINANCE}),
}

# Which roles may view each area, on top of the roles that may change it.
VIEW_RULES: dict[Area, frozenset[Role]] = {
    Area.TRADE_CONFIRMATION: frozenset({Role.AUDIT}),
    Area.SALES_CONTRACT: frozenset({Role.AUDIT}),
    Area.VESSEL: frozenset({Role.AUDIT}),
    Area.FINANCING: frozenset({Role.AUDIT}),
    Area.LC_PLAN: frozenset({Role.IMPORT_EXPORT, Role.AUDIT}),
    Area.GO_AHEAD: frozenset(),
    Area.LC: frozenset({Role.TREASURY, Role.FINANCE, Role.AUDIT}),
    Area.MIS: frozenset({Role.TRADE, Role.TREASURY, Role.FINANCE, Role.AUDIT}),
    Area.MASTERS: frozenset({Role.AUDIT}),
}


def has_live_session(user) -> bool:
    """Purpose:  Say whether the request comes from a signed-in, active user.
    Inputs:   user - the Django user of the request, or None.
    Output:   True only for an authenticated and active user.
    Errors:   none.
    Security: OWASP A01 - anonymous and switched-off users fail this check.
    Scope:    SOW steps 1-6
    """
    # All three conditions must hold.
    return bool(user and user.is_authenticated and user.is_active)


def roles_of(user) -> frozenset[Role]:
    """Purpose:  List the roles a signed-in user holds.
    Inputs:   user - the Django user of the request.
    Output:   the set of roles; empty for anonymous or inactive users.
    Errors:   none.
    Security: OWASP A01 - inactive or anonymous users hold no role (deny by default).
    Scope:    SOW steps 1-6
    """
    # Nobody without an active session gets a role.
    if not has_live_session(user):
        # Deny by default.
        return frozenset()
    # Read once per user object (one request), not once per row of a list.
    if getattr(user, "_role_cache", None) is None:
        # Group names that match a role name become roles; any other group is ignored.
        names = set(user.groups.values_list("name", flat=True))
        # Keep only known roles.
        user._role_cache = frozenset(role for role in Role if role.value in names)
    # Roles.
    return user._role_cache


def can_change(user, area: Area) -> bool:
    """Purpose:  Say whether the user may change records in one area.
    Inputs:   user - the Django user; area - the area being changed.
    Output:   True when one of the user's roles is allowed to change the area.
    Errors:   none.
    Security: OWASP A01 - the single change rule for the whole API.
    Scope:    SOW steps 1-6
    """
    # Any shared role is enough.
    return bool(roles_of(user) & CHANGE_RULES[area])


def can_view(user, area: Area) -> bool:
    """Purpose:  Say whether the user may view records in one area.
    Inputs:   user - the Django user; area - the area being viewed.
    Output:   True when the user may change the area or holds a view role for it.
    Errors:   none.
    Security: OWASP A01 - the single view rule for the whole API.
    Scope:    SOW steps 1-6
    """
    # Anyone who may change an area may also view it.
    allowed = CHANGE_RULES[area] | VIEW_RULES[area]
    # Any shared role is enough.
    return bool(roles_of(user) & allowed)


def require_change(user, area: Area) -> None:
    """Purpose:  Stop the request when the user may not change the area.
    Inputs:   user - the Django user; area - the area being changed.
    Output:   none.
    Errors:   AccessDenied when the user's roles do not allow the change.
    Security: OWASP A01 - fail closed.
    Scope:    SOW steps 1-6
    """
    # Refuse with a stable code the screens understand.
    if not can_change(user, area):
        # Same message for every area; the code says which one.
        raise AccessDenied(
            code=f"{area.value.upper()}_CHANGE_DENIED",
            message="You do not have access to change this.",
        )


def require_view(user, area: Area) -> None:
    """Purpose:  Stop the request when the user may not view the area.
    Inputs:   user - the Django user; area - the area being viewed.
    Output:   none.
    Errors:   AccessDenied when the user's roles do not allow viewing.
    Security: OWASP A01 - fail closed.
    Scope:    SOW steps 1-6
    """
    # Refuse with a stable code the screens understand.
    if not can_view(user, area):
        # Same message for every area; the code says which one.
        raise AccessDenied(
            code=f"{area.value.upper()}_VIEW_DENIED",
            message="You do not have access to view this.",
        )
