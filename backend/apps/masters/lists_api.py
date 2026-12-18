"""Module: masters / admin lists API.
The admin lists: approved class societies (Q8), OGL statuses (Q-S5-F18-1) and reference rates (D27). An
empty list means the related value is checked or typed by hand. Stored in the
settings the step modules read: "approved_class_societies" (Step 3 checklist), "reference_rates"
(Step 4 quotes) and "lc_ogl_statuses" (Step 5 draft), as entries separated by commas.
Scope: contract lists() / saveLists() -> GET/PUT /api/settings/lists
"""

import re

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import record_action
from apps.core.errors import ValidationFailed
from apps.core.views import require_admin, require_setup_view
from apps.masters.models import AppSetting
from apps.masters.parsers import short_texts
from apps.masters.settings_api import settings_of

# Admin list keys by screen name.
LISTS = {
    "classSocieties": "approved_class_societies",
    "oglStatuses": "lc_ogl_statuses",
    "referenceRates": "reference_rates",
}
# What each list setting does, for a row made on first save.
DESCRIPTIONS = {
    "approved_class_societies": "Approved class societies, separated by commas. Empty: checked by hand.",
    "lc_ogl_statuses": "OGL statuses offered on the LC draft, separated by commas. Empty: typed by hand.",
    "reference_rates": "Reference rates for a bank quote, separated by commas. Empty: typed by hand.",
}
# Separators of stored entries (the step modules split on these).
SEPARATORS = re.compile(r"[,;\n]")
# Most entries and characters per list entry.
LIST_MAX, ENTRY_MAX = 100, 120


def lists_view() -> dict:
    """Purpose:  The admin lists in the Lists shape.
    Inputs:   none.
    Output:   {"classSocieties": [...], "oglStatuses": [...], "referenceRates": [...]}; empty when not set.
    Errors:   none.
    Security: none.
    Scope:    contract lists()
    """
    # Rows that exist.
    rows = settings_of(LISTS.values())
    # Entries split on the separators.
    return {name: entries(getattr(rows.get(key), "value", "")) for name, key in LISTS.items()}


def entries(text: str) -> list[str]:
    """Purpose:  Split a stored list into its entries.
    Inputs:   text - stored value.
    Output:   trimmed entries without blanks and repeats.
    Errors:   none.
    Security: none.
    Scope:    contract lists()
    """
    # Split and trim, without repeats, in order.
    return list(dict.fromkeys(item.strip() for item in SEPARATORS.split(text) if item.strip()))


def list_text(value) -> str:
    """Purpose:  Check one admin list and turn it into stored text.
    Inputs:   value - list of texts.
    Output:   the entries, trimmed and without repeats, joined by commas.
    Errors:   ValidationFailed for a non-list, too many entries or a long entry.
    Security: OWASP A03 - type and size checked.
    Scope:    contract saveLists
    """
    # A short list of short texts.
    if not short_texts(value, LIST_MAX, ENTRY_MAX) or any(SEPARATORS.search(item) for item in value):
        # Plain message.
        raise ValidationFailed(
            code="LIST_INVALID",
            message="Enter at most 100 entries of at most 120 characters, without commas.",
        )
    # Trimmed, without blanks and repeats, in order.
    return ", ".join(entries(", ".join(value)))


@api_view(["GET", "PUT"])
def lists(request: Request) -> Response:
    """Purpose:  Read or save the admin lists (class societies, OGL statuses, reference rates).
    Inputs:   request - GET, or PUT with a Lists body.
    Output:   the Lists dict.
    Errors:   AccessDenied, ValidationFailed.
    Security: OWASP A01 any role reads, admin saves; A09 audited.
    Scope:    contract lists() / saveLists() -> GET/PUT /api/settings/lists
    """
    # Any role or an administrator reads.
    require_setup_view(request.user)
    # Saving.
    if request.method == "PUT":
        # Admin only.
        require_admin(request.user)
        # Checked and saved.
        save_lists(request.data, request.user)
    # Screen shape.
    return Response(lists_view())


def save_lists(body, user) -> None:
    """Purpose:  Save the admin lists that were sent and audit the change.
    Inputs:   body - {"classSocieties", "oglStatuses", "referenceRates"}; user - who saves.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A03 checked lists; A09 one audit row per list.
    Scope:    contract saveLists
    """
    # Object body.
    data = body if isinstance(body, dict) else {}
    # Checked text per key, for the lists sent.
    values = {key: list_text(data[name]) for name, key in LISTS.items() if name in data}
    # Save and audit together.
    with transaction.atomic():
        # Each list row, made on first save.
        for key in values:
            # Row.
            row = AppSetting.objects.get_or_create(key=key, defaults={"description": DESCRIPTIONS[key]})[0]
            # New value.
            row.value = values[row.key]
            # Save.
            row.save(update_fields=["value"])
            # Audit row.
            record_action(user, "LIST_SAVED", row, f"Changed list {row.key}")
