"""Module: mailbox / mailbox settings panel.
The mailbox panel (address, last check, connection) and the confidence thresholds the review screens
use. Thresholds and the last check time are business settings (masters AppSetting rows).
Scope: P-M14 (single mailbox), D16 (Microsoft Graph); docs/OPEN_QUESTIONS.md (thresholds)
"""

from datetime import UTC, datetime, timedelta

from django.conf import settings

from apps.core.errors import ValidationFailed
from apps.core.providers import is_filled
from apps.mailbox.models import InboundEmail
from apps.masters.models import AppSetting, setting

# Setting keys of the confidence thresholds (percent).
THRESHOLD_KEYS = ("confidence_high", "confidence_medium")
# Highest percent a threshold may take.
PERCENT_MAX = 100
# Setting key of the last mailbox check time.
SYNC_KEY = "mailbox_last_sync"


def thresholds() -> dict:
    """Purpose:  The confidence thresholds (percent) the review screens use.
    Inputs:   none.
    Output:   {"high", "medium"}.
    Errors:   none.
    Security: none.
    Scope:    see docs/OPEN_QUESTIONS.md (thresholds are an admin setting)
    """
    # Stored as text settings.
    high, medium = (setting(key) for key in THRESHOLD_KEYS)
    # Numbers for the screen.
    return {"high": int(high or 0), "medium": int(medium or 0)}


def save_thresholds(body) -> AppSetting | None:
    """Purpose:  Save new thresholds after checking them.
    Inputs:   body - {"high", "medium"}, whole numbers.
    Output:   the high threshold setting row (for the audit row), or None when it is missing.
    Errors:   ValidationFailed unless both are whole numbers and 0 <= medium < high <= 100.
    Security: OWASP A03 - whole numbers only (no text, no booleans), inside a fixed range.
    Scope:    API_CONTRACT PUT /settings/thresholds
    """
    # Both values, in key order, whole numbers only.
    values = threshold_values(body)
    # Order and range.
    if not 0 <= values[1] < values[0] <= PERCENT_MAX:
        # Plain message.
        raise ValidationFailed(code="THRESHOLDS_INVALID", message="High must be above medium, both 0 to 100.")
    # Save both.
    for key, value in zip(THRESHOLD_KEYS, values, strict=True):
        # One row per key.
        AppSetting.objects.filter(key=key).update(value=str(value))
    # Row for the audit trail.
    return AppSetting.objects.filter(key=THRESHOLD_KEYS[0]).first()


def threshold_values(body) -> list[int]:
    """Purpose:  Read the high and medium thresholds as whole numbers.
    Inputs:   body - {"high", "medium"}.
    Output:   [high, medium].
    Errors:   ValidationFailed when either is missing or not a whole number.
    Security: OWASP A03 - type checked.
    Scope:    contract saveThresholds
    """
    # Both values, in key order.
    values = [body.get(name) for name in ("high", "medium")] if isinstance(body, dict) else [None]
    # Whole numbers only (true and false are not numbers).
    if not all(type(value) is int for value in values):
        # Plain message.
        raise ValidationFailed(code="THRESHOLDS_INVALID", message="Enter whole numbers.")
    # Values.
    return values


def mark_synced() -> AppSetting | None:
    """Purpose:  Store the time of the mailbox check that just ran.
    Inputs:   none.
    Output:   the "last mailbox check" setting row, or None when it is missing.
    Errors:   none.
    Security: none.
    Scope:    API_CONTRACT POST /mailbox/sync
    """
    # Now, to the minute, in UTC.
    now = datetime.now(UTC).isoformat(timespec="minutes")
    # Save on the setting row.
    AppSetting.objects.filter(key=SYNC_KEY).update(value=now)
    # Row for the audit trail.
    return AppSetting.objects.filter(key=SYNC_KEY).first()


def mailbox_settings() -> dict:
    """Purpose:  The mailbox panel: address, last check, connection and thresholds.
    Inputs:   none.
    Output:   the MailboxSettings dict.
    Errors:   none.
    Security: no secret is sent; only the mailbox address.
    Scope:    P-M14 (single mailbox); D16 (Microsoft Graph)
    """
    # Graph when configured; without it the address is empty and the screen says no mailbox is connected.
    graph = is_filled(settings.GRAPH)
    # Emails in the last seven days.
    week = InboundEmail.objects.filter(received_at__gte=datetime.now(UTC) - timedelta(days=7)).count()
    # Panel shape.
    return {
        "address": settings.GRAPH["mailbox"] if graph else "",
        "lastSync": setting(SYNC_KEY),
        "connected": graph or settings.MAIL_DROP_DIR.exists(),
        "emailsThisWeek": week,
        "thresholds": thresholds(),
    }
