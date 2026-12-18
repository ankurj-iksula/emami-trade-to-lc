"""Module: masters / rules and email templates API.
Rules are the vessel limit settings the Step 3 check reads (an empty limit means "check by hand").
Templates are the email template settings, stored as "<id>_subject_template" and "<id>_body_template".
Only settings that exist are shown; nothing is invented.
Scope: SOW step 3 (limits, Q7), step 4 (RFQ template, Q-S4-M01-1)
"""

import re

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import record_action
from apps.core.errors import NotFound, ValidationFailed
from apps.core.views import require_admin, require_setup_view
from apps.masters.models import AppSetting
from apps.masters.parsers import is_text
from apps.masters.rfq_templates import new_rows, own_bank, use_own

# Rule id: setting key, name, criterion with {limit}, largest limit. Only the limits Q7 names (vessel
# age and demurrage); the SIRE and drydock settings feed no check, so they are not shown.
RULES = {
    "age": ("vessel_max_age_years", "Vessel age", "Vessel is at most {limit} years old.", 100),
    "demurrage": (
        "vessel_max_demurrage_usd",
        "Demurrage",
        "Demurrage is at most {limit} USD per day.",
        1_000_000,
    ),
}
# Criterion shown while a limit is empty.
BY_HAND = "No limit set: this is checked by hand."
# Template ids with a known name and use.
TEMPLATE_NAMES = {
    "rfq": ("RFQ to bank", "Step 4, for each bank without its own RFQ text"),
    "quote_request": ("Quote request to finance", "Step 4, sent by itself when a line is complete"),
}
# Template setting key endings.
SUBJECT_END, BODY_END = "_subject_template", "_body_template"
# Placeholders such as {bank}.
PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


def settings_of(keys) -> dict[str, AppSetting]:
    """Purpose:  Load setting rows by key.
    Inputs:   keys - setting keys.
    Output:   {key: row} for the keys that exist.
    Errors:   none.
    Security: none.
    Scope:    admin settings
    """
    # One query.
    return {row.key: row for row in AppSetting.objects.filter(key__in=list(keys))}


def rule_view(rule_id: str, row: AppSetting) -> dict:
    """Purpose:  One limit setting in the Rule shape.
    Inputs:   rule_id - rule id; row - its setting row.
    Output:   {id, name, on, limit, crit}; "on" is False while the limit is empty (check by hand).
    Errors:   none.
    Security: none.
    Scope:    SOW step 3 (Q7)
    """
    # Name and criterion.
    _key, name, crit, _high = RULES[rule_id]
    # Limit, when set.
    limit = int(row.value) if row.value.isdigit() else None
    # Screen shape.
    return {
        "id": rule_id,
        "name": name,
        "on": limit is not None,
        "limit": limit,
        "crit": crit if limit else BY_HAND,
    }


@api_view(["GET"])
def rule_list(request: Request) -> Response:
    """Purpose:  The vessel limit settings that exist.
    Inputs:   request - GET.
    Output:   list of Rule dicts.
    Errors:   AccessDenied for users with no role.
    Security: OWASP A01 - every role reads them (the Step 3 check shows them).
    Scope:    contract rules() -> GET /api/rules
    """
    # Any role or an administrator.
    require_setup_view(request.user)
    # Rows that exist.
    rows = settings_of(entry[0] for entry in RULES.values())
    # Screen shape, in rule order.
    return Response(
        [rule_view(rule_id, rows[entry[0]]) for rule_id, entry in RULES.items() if entry[0] in rows]
    )


def rule_body(body) -> dict:
    """Purpose:  A rule body with a true or false "on" flag; anything else counts as switched on.
    Inputs:   body - from the request.
    Output:   the body, or {"on": True} (which then fails the limit check).
    Errors:   none.
    Security: OWASP A03 - type checked.
    Scope:    contract saveRule
    """
    # Object with a flag.
    return body if isinstance(body, dict) and isinstance(body.get("on"), bool) else {"on": True}


def limit_text(body, high: int) -> str:
    """Purpose:  The stored limit of a rule save: empty when switched off.
    Inputs:   body - {on, limit}; high - largest limit.
    Output:   the limit as text, or "".
    Errors:   ValidationFailed for a missing on flag or a limit that is not a whole number in range.
    Security: OWASP A03 - booleans and whole numbers only.
    Scope:    contract saveRule
    """
    # Object with an on flag.
    data = rule_body(body)
    # Switched off: check by hand.
    if not data["on"]:
        # Empty limit.
        return ""
    # Limit of a switched-on rule.
    limit = data.get("limit")
    # Whole number in range.
    if type(limit) is not int or not 1 <= limit <= high:
        # Plain message.
        raise ValidationFailed(
            code="RULE_LIMIT", message=f"Enter a whole number from 1 to {high} to switch the rule on."
        )
    # Text.
    return str(limit)


@api_view(["PUT"])
def rule_save(request: Request, rule_id: str) -> Response:
    """Purpose:  Set or clear one vessel limit.
    Inputs:   request - PUT with a Rule body; rule_id - rule id.
    Output:   the saved Rule dict.
    Errors:   AccessDenied, NotFound, ValidationFailed.
    Security: OWASP A01 admin only; A03 checked limit; A09 audited.
    Scope:    contract saveRule -> PUT /api/rules/{id}
    """
    # Admin only.
    require_admin(request.user)
    # Screen shape of the saved limit.
    return Response(rule_view(rule_id, set_limit(rule_id, request.data, request.user)))


def set_limit(rule_id: str, body, user) -> AppSetting:
    """Purpose:  Check and store one vessel limit.
    Inputs:   rule_id - rule id; body - {on, limit}; user - who saves, or None for the server command.
    Output:   the saved setting row.
    Errors:   NotFound, ValidationFailed.
    Security: OWASP A03 checked limit; A09 audited.
    Scope:    contract saveRule
    """
    # Known rule with an existing setting.
    row = settings_of([RULES[rule_id][0]]).get(RULES[rule_id][0]) if rule_id in RULES else None
    # Unknown.
    if row is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # New value.
    row.value = limit_text(body, RULES[rule_id][3])
    # Save and audit together.
    with transaction.atomic():
        # Row.
        row.save(update_fields=["value"])
        # Audit row.
        record_action(user, "RULE_SAVED", row, f"{RULES[rule_id][1]} limit: {row.value or 'checked by hand'}")
    # Saved row.
    return row


def template_rows() -> dict[str, tuple[AppSetting, AppSetting]]:
    """Purpose:  Every email template that has both a subject and a body setting.
    Inputs:   none.
    Output:   {template id: (subject row, body row)}.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4 (RFQ template), step 5 (LC pack email when its settings exist)
    """
    # Template settings.
    rows = {row.key: row for row in AppSetting.objects.filter(key__endswith="_template")}
    # Ids with both parts.
    ids = [key.removesuffix(SUBJECT_END) for key in rows if key.removesuffix(SUBJECT_END) + BODY_END in rows]
    # Pairs.
    return {tid: (rows[tid + SUBJECT_END], rows[tid + BODY_END]) for tid in ids}


def template_view(tid: str, pair: tuple) -> dict:
    """Purpose:  One email template in the Template shape.
    Inputs:   tid - template id; pair - (subject row, body row).
    Output:   {id, name, used, subject, body}.
    Errors:   none.
    Security: none.
    Scope:    contract templates()
    """
    # The bank, for a bank's own RFQ text.
    bank = own_bank(tid)
    # Name and use, else from the setting.
    other = (f"RFQ to {bank}", "Step 4, for this bank only") if bank else (tid, pair[0].description)
    # A known template wins.
    name, used = TEMPLATE_NAMES.get(tid, other)
    # Screen shape.
    return {"id": tid, "name": name, "used": used, "subject": pair[0].value, "body": pair[1].value}


@api_view(["GET"])
def template_list(request: Request) -> Response:
    """Purpose:  The email templates that exist.
    Inputs:   request - GET.
    Output:   list of Template dicts.
    Errors:   AccessDenied for users with no role.
    Security: OWASP A01 - every role reads them (RFQ and pack screens fill emails from them).
    Scope:    contract templates() -> GET /api/templates
    """
    # Any role or an administrator.
    require_setup_view(request.user)
    # Screen shape.
    return Response([template_view(tid, pair) for tid, pair in sorted(template_rows().items())])


def template_text(value, allowed: set[str], limit: int) -> str:
    """Purpose:  Check one template text and its placeholders.
    Inputs:   value - subject or body; allowed - placeholder names; limit - most characters.
    Output:   the text.
    Errors:   ValidationFailed for empty or long text, an unknown placeholder or a stray brace.
    Security: OWASP A03 - only known {name} placeholders, so a template can never reach other data.
    Scope:    contract saveTemplate
    """
    # Text of the right size.
    if not is_text(value, limit) or not value.strip():
        # Plain message.
        raise ValidationFailed(code="TEMPLATE_TEXT", message=f"Enter the text, at most {limit} characters.")
    # Placeholders used, and what is left without them.
    used, rest = set(PLACEHOLDER.findall(value)), PLACEHOLDER.sub("", value)
    # Known names and no stray braces.
    if not used <= allowed or set("{}") & set(rest):
        # Plain message naming the allowed fields.
        raise ValidationFailed(
            code="TEMPLATE_FIELDS", message="Use only these fields: " + ", ".join(sorted(allowed)) + "."
        )
    # Text.
    return value


@api_view(["PUT"])
def template_save(request: Request, tid: str) -> Response:
    """Purpose:  Save one email template's subject and body.
    Inputs:   request - PUT with a Template body; tid - template id.
    Output:   the saved Template dict.
    Errors:   AccessDenied, NotFound, ValidationFailed.
    Security: OWASP A01 admin only; A03 placeholders limited to the ones the template offers;
              A09 audited.
    Scope:    contract saveTemplate -> PUT /api/templates/{id}
    """
    # Admin only.
    require_admin(request.user)
    # Screen shape of the saved template.
    return Response(template_view(tid, set_template(tid, request.data, request.user)))


def set_template(tid: str, body, user) -> tuple[AppSetting, AppSetting]:
    """Purpose:  Check and store one email template's subject and body.
    Inputs:   tid - template id; body - {"subject", "body"}; user - who saves, or None for the command.
    Output:   the saved (subject row, body row).
    Errors:   NotFound, ValidationFailed.
    Security: OWASP A03 placeholders limited to the ones the template offers; A09 audited.
    Scope:    contract saveTemplate
    """
    # The template's rows, new rows for a bank's own RFQ text, or 404.
    pair = template_rows().get(tid) or new_rows(tid) or missing()
    # Fields named in the setting description and in the stored texts.
    allowed = set(PLACEHOLDER.findall(pair[0].description + pair[0].value + pair[1].value))
    # Checked texts.
    data = body if isinstance(body, dict) else {}
    # Subject, then body.
    pair[0].value, pair[1].value = (
        template_text(data.get("subject"), allowed, 300),
        template_text(data.get("body"), allowed, 10000),
    )
    # Save and audit together.
    with transaction.atomic():
        # Both rows.
        list(map(AppSetting.save, pair))
        # A bank with its own RFQ text uses it from now on.
        use_own(tid)
        # Audit row.
        record_action(user, "TEMPLATE_SAVED", pair[0], f"Changed email template: {tid}")
    # Saved rows.
    return pair


def missing():
    """Purpose:  Raise the typed not-found error.
    Inputs:   none.
    Output:   never returns.
    Errors:   NotFound.
    Security: none.
    Scope:    admin settings
    """
    # Typed error.
    raise NotFound(code="NOT_FOUND", message="The record was not found.")
