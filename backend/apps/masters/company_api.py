"""Module: masters / company settings API.
The company values the screens need: the LC applicant (field 50) and the copy address of RFQ emails,
both kept as admin settings. The company mail domain is shown only: it limits who may get bank emails,
so it is a server setting that an admin cannot widen on screen.
Scope: D27; SOW step 4 (RFQ), step 5 (field 50); GET/PUT /api/settings/company
"""

from django.conf import settings
from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import record_action
from apps.core.errors import ValidationFailed
from apps.core.views import require_admin, require_setup_view
from apps.masters import parsers as p
from apps.masters.models import AppSetting
from apps.masters.settings_api import settings_of

# Screen key to setting key.
KEYS = {"applicant": "lc_applicant", "rfqCc": "rfq_cc"}
# What each setting does, for a row made on first save.
DESCRIPTIONS = {
    "lc_applicant": "Applicant name and address for LC field 50.",
    "rfq_cc": "Address that gets a copy of every RFQ email. Empty: no copy.",
}
# Most characters of the applicant name and address.
APPLICANT_CHARS = 400


def company_email(value) -> str:
    """Purpose:  Check an address of the company.
    Inputs:   value - the address, or "" for none.
    Output:   the address in lower case, or "".
    Errors:   ValidationFailed for a wrong form or another domain.
    Security: OWASP A03/A04 - copies of bank emails stay inside the company.
    Scope:    SOW step 4 (RFQ copy)
    """
    # Right form, or empty.
    address = p.email(value).lower()
    # Company domain only.
    if address and not address.endswith("@" + settings.COMPANY_MAIL_DOMAIN.lower()):
        # Plain message.
        raise p.refuse("Copy address", f"use an address that ends in @{settings.COMPANY_MAIL_DOMAIN}.")
    # Address.
    return address


# Check of each setting.
PARSERS = {"lc_applicant": p.text("Applicant", APPLICANT_CHARS), "rfq_cc": company_email}


def company_view() -> dict:
    """Purpose:  The company settings in their screen shape.
    Inputs:   none.
    Output:   {"applicant", "rfqCc", "mailDomain"}; empty text when not set.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Rows that exist.
    rows = settings_of(KEYS.values())
    # Stored values and the domain of the server setting.
    return {name: getattr(rows.get(key), "value", "") for name, key in KEYS.items()} | {
        "mailDomain": settings.COMPANY_MAIL_DOMAIN
    }


@api_view(["GET", "PUT"])
def company(request: Request) -> Response:
    """Purpose:  Read or save the company settings.
    Inputs:   request - GET, or PUT with {"applicant"?, "rfqCc"?}.
    Output:   the company settings.
    Errors:   AccessDenied, ValidationFailed.
    Security: OWASP A01 any role reads, admin saves; A09 audited.
    Scope:    D27
    """
    # Any role or an administrator reads.
    require_setup_view(request.user)
    # Saving.
    if request.method == "PUT":
        # Admin only.
        require_admin(request.user)
        # Checked and saved.
        save_company(request.data, request.user)
    # Screen shape.
    return Response(company_view())


def save_company(body, user) -> None:
    """Purpose:  Check and save the company settings that were sent.
    Inputs:   body - {"applicant"?, "rfqCc"?}; user - who saves, or None for the server command.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 checked values; A09 one audit row per setting.
    Scope:    D27
    """
    # Object body only.
    if not isinstance(body, dict):
        # Plain message.
        raise ValidationFailed(code="COMPANY_INVALID", message="Send the company settings.")
    # Checked text per key, for the settings sent.
    values = {key: PARSERS[key](body[name]) for name, key in KEYS.items() if name in body}
    # Save and audit together.
    with transaction.atomic():
        # Each setting sent.
        for key, value in values.items():
            # One row.
            save_setting(key, value, user)


def save_setting(key: str, value: str, user) -> None:
    """Purpose:  Store one checked company setting and audit it.
    Inputs:   key, value - the setting; user - who saves, or None for the server command.
    Output:   none.
    Errors:   none beyond database errors.
    Security: OWASP A09 audited.
    Scope:    D27
    """
    # Row, made on first save.
    row = AppSetting.objects.get_or_create(key=key, defaults={"description": DESCRIPTIONS[key]})[0]
    # New value.
    row.value = value
    # Save.
    row.save(update_fields=["value"])
    # Audit row.
    record_action(user, "SETTING_SAVED", row, f"Changed setting {key}")
