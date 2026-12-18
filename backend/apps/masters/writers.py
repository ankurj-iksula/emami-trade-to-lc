"""Module: masters / master data saves.
Maps the screen shapes onto the master tables. Each kind lists its screen keys, the column each one
fills and the check it passes. Keys the tables do not store are ignored, never invented.
Scope: contract saveMaster -> PUT /api/masters/{kind}/{id}
"""

from django.db import IntegrityError, transaction

from apps.core.audit import record_action
from apps.core.errors import NotFound, ValidationFailed
from apps.masters import parsers as p
from apps.masters.clauses import split_clauses
from apps.masters.models import Bank, Commodity, Port, Supplier, Vessel
from apps.masters.settings_api import template_rows


def rfq_template(value) -> str:
    """Purpose:  Check a bank's RFQ template id.
    Inputs:   value - template id, or null for none.
    Output:   the id, or "" for none (then no RFQ can be sent to the bank, Q-S4-M01-1).
    Errors:   ValidationFailed for an id that is not an existing email template.
    Security: OWASP A03 - only existing template ids.
    Scope:    SOW step 4 (RFQ template per bank)
    """
    # None chosen.
    if value in (None, ""):
        # Empty.
        return ""
    # Existing template ids only.
    if value not in template_rows():
        # Plain message.
        raise p.refuse("RFQ template", "choose a template from the list.")
    # Id.
    return value


# Most characters in one of the bank's own field texts (48, 71B, 78).
BANK_TEXT_CHARS = 2000
# Screen key, model column and check, per kind; "bankText.charges" is key "charges" inside "bankText".
SPECS = {
    "suppliers": (
        ("name", "name", p.text("Name", 200, required=True)),
        ("short", "short_name", p.text("Short name", 30)),
        ("address", "address", p.text("Address", 400)),
        ("country", "country", p.text("Country", 80)),
        ("lcType", "preferred_lc_type", p.text("LC type", 120)),
        ("status", "is_active", p.choice("Status", {"Active": True, "Draft": False})),
        ("documents", "documents_46a", p.entry_lines("Documents required (46A)")),
        ("conditions", "conditions_47a", p.entry_lines("Additional conditions (47A)")),
    ),
    "banks": (
        ("name", "name", p.text("Name", 120, required=True)),
        ("short", "short_name", p.text("Short name", 30)),
        ("branch", "branch", p.text("Branch", 120)),
        ("swift", "swift_code", p.swift),
        ("email", "rfq_email", p.email),
        ("limitM", "limit_usd", p.millions),
        ("rfqTemplateId", "rfq_template", rfq_template),
        ("bankText.presentation", "presentation_48", p.text("Period for presentation (48)", BANK_TEXT_CHARS)),
        ("bankText.charges", "charges_71b", p.text("Charges (71B)", BANK_TEXT_CHARS)),
        (
            "bankText.instructions",
            "instructions_78",
            p.text("Instructions to the bank (78)", BANK_TEXT_CHARS),
        ),
    ),
    "commodities": (
        ("hs", "hs_code", p.text("HS code", 12, required=True)),
        ("name", "description", p.text("Name", 200, required=True)),
        ("origins", "common_origins", p.text("Origins", 200)),
        ("spec", "quality_spec", p.text("Specification", 200)),
    ),
    "ports": (
        ("name", "name", p.text("Name", 120, required=True)),
        ("code", "code", p.text("Port code", 10)),
        (
            "type",
            "kind",
            p.choice("Type", {"Load": "load", "Discharge": "discharge", "Load and discharge": "both"}),
        ),
        ("draft", "max_draft_m", p.number("Maximum draft", 50)),
        ("isps", "is_isps", p.choice("ISPS", {True: True, False: False})),
    ),
    "vessels": (
        ("name", "name", p.text("Name", 120, required=True)),
        ("flag", "flag", p.text("Flag", 60)),
        ("built", "built_year", p.number("Year built", 2100, whole=True)),
        ("dwt", "dwt", p.number("Deadweight", 2_000_000, whole=True)),
        ("tankCbm", "capacity_m3", p.number("Tank capacity", 2_000_000, whole=True)),
        ("cls", "classification_society", p.text("Class", 120)),
        ("pi", "pi_cover", p.text("P and I club", 120)),
        ("drydock", "last_drydock", p.day("Last drydock")),
        ("sire", "sire_last", p.day("Last SIRE inspection")),
    ),
}
# Digits in an IMO number.
IMO_DIGITS = 7
# Table of each kind.
MODELS = {"suppliers": Supplier, "banks": Bank, "commodities": Commodity, "ports": Port, "vessels": Vessel}


def row_for(kind: str, key: str):
    """Purpose:  The row a save changes, or a new row.
    Inputs:   kind - master kind; key - id from the path (IMO number for vessels).
    Output:   the existing row, or an unsaved new row.
    Errors:   NotFound for a number that is not a row; ValidationFailed for a bad IMO number.
    Security: OWASP A03 - ids are numbers; a screen code (not a number) means a new row.
    Scope:    API_CONTRACT PUT /masters/{kind}/{id}
    """
    # Vessels are keyed by IMO number.
    if kind == "vessels":
        # Existing or new vessel.
        return vessel_for(key)
    # A screen code of a new row.
    if not key.isdigit():
        # New row; the server gives the id.
        return MODELS[kind]()
    # Existing row or 404.
    return MODELS[kind].objects.filter(pk=int(key)).first() or not_found()


def vessel_for(imo: str) -> Vessel:
    """Purpose:  The vessel with this IMO number, or a new one.
    Inputs:   imo - IMO number from the URL.
    Output:   the vessel (unsaved when new).
    Errors:   ValidationFailed when the IMO number is not 7 digits.
    Security: OWASP A03.
    Scope:    BRD S3 (vessel master keyed by IMO number)
    """
    # Seven digits.
    if not (imo.isdigit() and len(imo) == IMO_DIGITS):
        # Plain message.
        raise p.refuse("IMO number", "enter the 7 digits of the IMO number.")
    # Existing or new.
    return Vessel.objects.filter(imo_number=imo).first() or Vessel(imo_number=imo)


def not_found():
    """Purpose:  Raise the typed not-found error.
    Inputs:   none.
    Output:   never returns.
    Errors:   NotFound.
    Security: OWASP A01 - same answer for every missing row.
    Scope:    master data saves
    """
    # Typed error.
    raise NotFound(code="NOT_FOUND", message="The record was not found.")


def apply(row, kind: str, data: dict) -> None:
    """Purpose:  Check and copy the screen values onto the row.
    Inputs:   row - the row; kind - master kind; data - the body.
    Output:   none.
    Errors:   ValidationFailed from the checks.
    Security: OWASP A03 - only listed keys are read; required keys are checked even when missing.
    Scope:    master data saves
    """
    # Each listed key that is present or required.
    for key, column, parse in SPECS[kind]:
        # Skip keys the body leaves out, unless required.
        if key not in data and not getattr(parse, "required", False):
            # Next key.
            continue
        # Checked value.
        value = parse(data.get(key))
        # KEEP leaves the stored value.
        if value is not p.KEEP:
            # Store.
            setattr(row, column, value)


def digit_ids(value) -> list[int] | None:
    """Purpose:  A list of ids sent as numbers or digit texts.
    Inputs:   value - from the body.
    Output:   the ids, or None when the value is not such a list.
    Errors:   none.
    Security: OWASP A03 - type checked.
    Scope:    master data saves
    """
    # A list of digits only.
    if not isinstance(value, list) or not all(str(item).isdigit() for item in value):
        # Not ids.
        return None
    # Numbers.
    return [int(item) for item in value]


def bank_ids(value) -> list[int]:
    """Purpose:  Check a supplier's preferred bank ids.
    Inputs:   value - list of bank ids from the body.
    Output:   the ids of existing banks.
    Errors:   ValidationFailed for a non-list or an unknown bank.
    Security: OWASP A03 - ids must be existing bank rows.
    Scope:    SOW step 5 (supplier preferred banks)
    """
    # Text or number ids only.
    ids = digit_ids(value)
    # Every id must be an existing bank.
    if ids is None or Bank.objects.filter(pk__in=ids).count() != len(set(ids)):
        # Plain message.
        raise p.refuse("Banks", "choose banks from the bank master.")
    # Checked ids.
    return ids


def store(row, banks: list[int] | None, note: str, user) -> None:
    """Purpose:  Save a master row, its supplier banks when given, and an audit row.
    Inputs:   row - the row; banks - bank ids or None; note - audit sentence; user - who saves.
    Output:   none.
    Errors:   IntegrityError for a duplicate (handled by the caller).
    Security: OWASP A09 audited.
    Scope:    master data saves
    """
    # Row.
    row.save()
    # Supplier banks.
    if banks is not None:
        # Replace the links.
        row.preferred_banks.set(banks)
    # Audit row.
    record_action(user, "MASTER_SAVED", row, note)


def bank_text_keys(value) -> dict:
    """Purpose:  The bank's own field texts of the body, under the keys SPECS lists them by.
    Inputs:   value - the body's "bankText" object, or None when it is not sent.
    Output:   {"bankText.presentation": ..., ...} for the keys sent; empty when none is sent.
    Errors:   ValidationFailed when "bankText" is not an object.
    Security: OWASP A03 - type checked; only keys listed in SPECS are read later.
    Scope:    SOW step 5 (Bank Master, fields 48, 71B and 78)
    """
    # Not sent.
    if value is None:
        # Nothing to add.
        return {}
    # An object only.
    if not isinstance(value, dict):
        # Plain message.
        raise p.refuse("Bank text", "send presentation, charges and instructions as text.")
    # Prefixed keys.
    return {f"bankText.{key}": text for key, text in value.items()}


def clause_keys(data: dict) -> dict:
    """Purpose:  The 46A and 47A lists from the single clause list, for screens that send only that.
    Inputs:   data - the body.
    Output:   {"documents": [...], "conditions": [...]}; empty when "clauses" is not sent alone.
    Errors:   ValidationFailed when "clauses" is not a short list of texts.
    Security: OWASP A03 - type and size checked before the lines are read.
    Scope:    SOW step 5 (Supplier.clauses kept for the current screens)
    """
    # The two lists win; nothing to do without the single list.
    if "clauses" not in data or {"documents", "conditions"} & data.keys():
        # Nothing to add.
        return {}
    # Checked lines.
    lines = p.entry_lines("Clauses")(data["clauses"]).splitlines()
    # Sorted by their 46A mark.
    found = split_clauses(lines)
    # The two lists.
    return {"documents": found["46A"], "conditions": found["47A"]}


def prepared(body) -> dict:
    """Purpose:  The body with nested and older keys turned into the keys SPECS reads.
    Inputs:   body - the request body.
    Output:   a dict; a body that is not an object counts as empty.
    Errors:   ValidationFailed from bank_text_keys and clause_keys.
    Security: OWASP A03.
    Scope:    contract saveMaster
    """
    # Object body only.
    data = body if isinstance(body, dict) else {}
    # Bank texts, then the single clause list.
    return data | bank_text_keys(data.get("bankText")) | clause_keys(data)


def save_master(kind: str, key: str, body, user):
    """Purpose:  Create or change one master row and audit it.
    Inputs:   kind - master kind; key - id from the path; body - the screen row; user - who saves.
    Output:   the saved row.
    Errors:   ValidationFailed (bad value, or a name that already exists), NotFound.
    Security: OWASP A03 checked values; A09 audited; unique names give a plain message.
    Scope:    contract saveMaster
    """
    # Object body, with nested and older keys read.
    data = prepared(body)
    # Row and checked values.
    row = row_for(kind, key)
    # Values onto the row.
    apply(row, kind, data)
    # Preferred banks of a supplier, checked before saving.
    banks = bank_ids(data["banks"]) if kind == "suppliers" and "banks" in data else None
    try:
        # Save, links and audit together.
        with transaction.atomic():
            # Row, links and audit.
            store(row, banks, f"Saved {row._meta.verbose_name}: {row}", user)
    except IntegrityError as error:  # failure path
        # Unique name or code.
        raise ValidationFailed(
            code="MASTER_DUPLICATE", message="A record with this name or code already exists."
        ) from error
    # Saved row.
    return row
