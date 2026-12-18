"""Module: lc / declarations the user enters on each draft.
FEMA, OGL status, insurance value, the insurance policy copy and the LC expiry date are entered by
the user; the system never fills them (frontend Declarations). Each key has one checker that reads
the typed value and stores it on the draft.
Scope: BRD S5-F12, S5-F17, S5-F18, S5-F19, S5-D08; defaults Q-S5-F12-1, Q-S5-F17-1, Q-S5-F18-1,
       Q-S5-F19-1, Q-S5-D08-1
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from apps.core.audit import Change
from apps.core.errors import NotFound, ValidationFailed
from apps.lc import fema
from apps.lc.models import LCDocument
from apps.mailbox.files import attachment_trade
from apps.mailbox.models import Attachment
from apps.masters.models import setting

# File id of a policy copy: an upload or a generated pack file.
POLICY_ID = re.compile(r"^(att|lcd)-(\d{1,12})$")
# Longest OGL status accepted (the column size).
MAX_OGL_CHARS = 120
# Largest insurance value accepted.
MAX_VALUE = Decimal("1e13")


def bad(message: str) -> ValidationFailed:
    """Purpose:  The error for a declaration value that cannot be used.
    Inputs:   message - plain sentence.
    Output:   the error to raise.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # One code for every declaration.
    return ValidationFailed(code="DECLARATION_INVALID", message=message)


def set_fema(app, value) -> None:
    """Purpose:  Record that the user confirmed the FEMA declaration, or withdraw it.
    Inputs:   app - the draft; value - true or false.
    Output:   none; the caller saves the draft.
    Errors:   ValidationFailed for anything but true or false.
    Security: OWASP A03 - type checked.
    Scope:    BRD S5-F17; default Q-S5-F17-1
    """
    # Only a yes or no.
    if not isinstance(value, bool):
        # Plain message.
        raise bad("Confirm the FEMA declaration with yes or no.")
    # Store it.
    app.fema_confirmed = value


def set_fema_values(app, value) -> None:
    """Purpose:  Store the other choices or values the bank's FEMA form asks for.
    Inputs:   app - the draft; value - {name: text}; a null text removes that value.
    Output:   none; the caller saves the draft.
    Errors:   ValidationFailed for names or texts that cannot be used.
    Security: OWASP A03 - form and size checked.
    Scope:    BRD S5-F17; default Q-S5-F17-1
    """
    # Typed values over the stored ones.
    app.fema_values = fema.merged(app.fema_values, value)


def clean(value) -> str:
    """Purpose:  A typed value as trimmed text.
    Inputs:   value - text or None.
    Output:   the text; "" for None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # None reads as empty.
    return "" if value is None else str(value).strip()


def ogl_choices() -> list[str]:
    """Purpose:  The OGL statuses the admin allows.
    Inputs:   none.
    Output:   the list; empty means the user types the status.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F18-1
    """
    # Comma separated admin setting.
    return [item.strip() for item in setting("lc_ogl_statuses").split(",") if item.strip()]


def check_ogl(text: str) -> None:
    """Purpose:  Check an OGL status against the column size and the admin's list.
    Inputs:   text - the trimmed status.
    Output:   none.
    Errors:   ValidationFailed for a long text or one outside a filled list.
    Security: OWASP A03 - size and allowed set checked.
    Scope:    BRD S5-F18; default Q-S5-F18-1
    """
    # Admin list.
    choices = ogl_choices()
    # Size first.
    if len(text) > MAX_OGL_CHARS:
        # Plain message.
        raise bad("Shorten the OGL status.")
    # Outside a filled list.
    if text and choices and text not in choices:
        # Plain message.
        raise bad(f"Choose the OGL status from: {', '.join(choices)}.")


def set_ogl(app, value) -> None:
    """Purpose:  Set the OGL status, from the admin's list when the list is filled.
    Inputs:   app - the draft; value - the status text or None.
    Output:   none; the caller saves the draft.
    Errors:   ValidationFailed for a long text or one outside the admin's list.
    Security: OWASP A03 - size and allowed set checked.
    Scope:    BRD S5-F18; default Q-S5-F18-1 (empty list: the user types the status)
    """
    # Trimmed text; None clears it.
    text = clean(value)
    # Checked.
    check_ogl(text)
    # Store it.
    app.ogl_status = text


def set_insurance(app, value) -> None:
    """Purpose:  Set the insurance value typed by the user.
    Inputs:   app - the draft; value - a number or None.
    Output:   none; the caller saves the draft.
    Errors:   ValidationFailed for anything but a number above zero, up to the limit.
    Security: OWASP A03 - type and range checked.
    Scope:    BRD S5-F19; default Q-S5-F19-1 (never calculated)
    """
    # None clears it.
    amount = None if value is None else amount_of(value)
    # Store it.
    app.insurance_value = amount


def amount_of(value) -> Decimal:
    """Purpose:  Read a typed amount.
    Inputs:   value - a number or numeric text.
    Output:   the amount, rounded to cents.
    Errors:   ValidationFailed for anything else.
    Security: OWASP A03 - booleans and out-of-range values are refused.
    Scope:    BRD S5-F19
    """
    # Booleans are numbers in Python; refuse them.
    try:
        # Text form keeps the typed digits.
        amount = Decimal(str(value)).quantize(Decimal("0.01")) if not isinstance(value, bool) else None
    except InvalidOperation:  # failure path
        # Not a number.
        amount = None
    # Range check.
    if amount is None or not Decimal(0) < amount < MAX_VALUE:
        # Plain message.
        raise bad("Enter the insurance value as an amount above zero.")
    # The amount.
    return amount


def set_policy(app, value) -> None:
    """Purpose:  Attach the marine insurance policy copy (a stored file) to the draft.
    Inputs:   app - the draft; value - the file id ("att-<pk>" for an upload, "lcd-<pk>") or None.
    Output:   none; the caller saves the draft.
    Errors:   NotFound for an id that names no stored file.
    Security: OWASP A01 - only a stored file of the same trade.
    Scope:    BRD S5-D08; default Q-S5-D08-1
    """
    # None removes it.
    ref = clean(value)
    # Refuse an id of a file that is not stored.
    if ref and not known_file(app, ref):
        # Plain message.
        raise NotFound(code="FILE_NOT_FOUND", message="The file was not found.")
    # Store it.
    app.policy_ref = ref


def known_file(app, ref: str) -> bool:
    """Purpose:  Say whether a file id has the right form and names a stored file.
    Inputs:   app - the draft; ref - the file id.
    Output:   True when the file exists.
    Errors:   none.
    Security: OWASP A03 - form checked before any lookup.
    Scope:    BRD S5-D08
    """
    # Prefix and number.
    match = POLICY_ID.match(ref)
    # Both checks.
    return bool(match) and policy_exists(app, match.group(1), int(match.group(2)))


def policy_exists(app, prefix: str, pk: int) -> bool:
    """Purpose:  Say whether a policy file id names a stored file the draft may use.
    Inputs:   app - the draft; prefix - "att" or "lcd"; pk - the number.
    Output:   True when the file exists.
    Errors:   none.
    Security: OWASP A01 - generated files only from the same trade.
    Scope:    BRD S5-D08
    """
    # A stored file of this trade only.
    if prefix == "att":
        # The file, if stored.
        item = Attachment.objects.select_related("email").filter(pk=pk).first()
        # Same trade.
        return item is not None and attachment_trade(item) == app.trade_id
    # A file of this trade's LC packs.
    return LCDocument.objects.filter(pk=pk, application__trade_id=app.trade_id).exists()


def set_expiry(app, value) -> None:
    """Purpose:  Set the LC expiry date entered by the user.
    Inputs:   app - the draft; value - an ISO date text or None.
    Output:   none; the caller saves the draft.
    Errors:   ValidationFailed for a text that is not a date.
    Security: OWASP A03 - parsed, never stored as typed.
    Scope:    BRD S5-F12; default Q-S5-F12-1 (the system does not work the date out)
    """
    # None clears it.
    try:
        # Strict ISO date.
        app.expiry_date = None if value is None else date.fromisoformat(str(value)[:10])
    except ValueError:  # failure path
        # Plain message.
        raise bad("Enter the expiry date as a date.") from None


# Field name, sentence when set and sentence when cleared, per key.
WORDS = {
    "fema": ("FEMA declaration", "Confirmed the FEMA declaration", "Withdrew the FEMA declaration"),
    "femaValues": ("FEMA form values", "Set the FEMA form values", "Cleared the FEMA form values"),
    "ogl": ("OGL status", "Set the OGL status", "Cleared the OGL status"),
    "insuranceValue": ("Insurance value", "Set the insurance value", "Cleared the insurance value"),
    "policyFileId": ("Policy copy", "Attached the policy copy", "Removed the policy copy"),
    "expiry": ("LC expiry date", "Set the LC expiry date", "Cleared the LC expiry date"),
}
# Checker of each declaration key the screen sends.
SETTERS = {
    "fema": set_fema,
    "femaValues": set_fema_values,
    "ogl": set_ogl,
    "insuranceValue": set_insurance,
    "policyFileId": set_policy,
    "expiry": set_expiry,
}


def setter_of(key):
    """Purpose:  The checker for a declaration key.
    Inputs:   key - the key the screen sends.
    Output:   the checker function.
    Errors:   ValidationFailed for an unknown key.
    Security: OWASP A03 - known keys only.
    Scope:    SOW step 5
    """
    # Known keys only.
    setter = SETTERS.get(str(key))
    # Refuse others.
    if setter is None:
        # Plain message.
        raise bad("This declaration does not exist.")
    # The checker.
    return setter


def declarations_view(app) -> dict:
    """Purpose:  The draft's declarations in the frontend Declarations shape.
    Inputs:   app - the draft.
    Output:   {fema, femaValues, ogl, insuranceValue, policyFileId, expiry}.
    Errors:   none.
    Security: none; the file is named by id, never by its storage path.
    Scope:    SOW step 5
    """
    # Screen shape.
    return {
        "fema": app.fema_confirmed,
        "femaValues": dict(app.fema_values),
        "ogl": app.ogl_status or None,
        "insuranceValue": float(app.insurance_value) if app.insurance_value is not None else None,
        "policyFileId": app.policy_ref or None,
        "expiry": app.expiry_date.isoformat() if app.expiry_date else None,
    }


def policy_name(ref: str) -> str:
    """Purpose:  The file name of a policy copy.
    Inputs:   ref - the stored file id, or "".
    Output:   the file name, or "".
    Errors:   none.
    Security: the file name only, never the storage path.
    Scope:    BRD S5-D08
    """
    # Kind and number of the id.
    match = POLICY_ID.match(ref)
    # No policy copy.
    if match is None:
        # Empty.
        return ""
    # Upload or pack file.
    model = Attachment if match.group(1) == "att" else LCDocument
    # Its name.
    return model.objects.filter(pk=int(match.group(2))).values_list("filename", flat=True).first() or ""


def shown_values(app) -> dict[str, str]:
    """Purpose:  The declarations as text for the audit log.
    Inputs:   app - the draft.
    Output:   key to text; "" when nothing is set.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A08
    """
    # One text per key.
    return {
        "fema": "Confirmed" if app.fema_confirmed else "",
        "femaValues": fema.shown(app.fema_values),
        "ogl": app.ogl_status,
        "insuranceValue": "" if app.insurance_value is None else f"{app.insurance_value:,.2f}",
        "policyFileId": policy_name(app.policy_ref),
        "expiry": f"{app.expiry_date:%d %b %Y}" if app.expiry_date else "",
    }


def change(app, key, value) -> Change:
    """Purpose:  Check and store one declaration, and say what changed in plain words.
    Inputs:   app - the draft; key, value - as the screen sends them.
    Output:   the Change for the audit trail; the caller saves the draft.
    Errors:   ValidationFailed, NotFound from the key's checker.
    Security: OWASP A03 - each key has its own checker; A09 - old and new value audited.
    Scope:    BRD S5-A08, S5-F12, S5-F17..S5-F19, S5-D08
    """
    # Checker of the key.
    setter = setter_of(key)
    # Text before.
    old = shown_values(app)[key]
    # Stored.
    setter(app, value)
    # Text after.
    new = shown_values(app)[key]
    # Field name and both sentences.
    field, when_set, when_cleared = WORDS[key]
    # Sentence says which bank's draft.
    return Change(f"{when_set if new else when_cleared} for {app.bank}", field, old, new)
