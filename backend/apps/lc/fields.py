"""Module: lc / LC draft fields (SWIFT MT 700 layout of the bank's LC draft).
The one table of the fields shown on a pack: key, label, SWIFT tag, source, whether the user may
change it and whether the pack needs it before it is submitted. The screen addresses a field by its
key (editSwift key); the key is also the placeholder name in the bank's Word templates.
Scope: BRD S5-A05, S5-A08, S5-W05, S5-F01..S5-F16, S5-F22; defaults Q-S5-A08-1, Q-S5-A05-2,
       Q-S5-F12-1, Q-S5-F16-1
"""

from dataclasses import dataclass

from apps.core.errors import ValidationFailed


@dataclass(frozen=True)
class FieldDef:
    """One LC draft field."""

    # Stable key; also the placeholder name in the bank's Word templates.
    key: str
    # Plain label for the screen.
    label: str
    # SWIFT MT 700 tag, or "" for fields that are not SWIFT fields.
    tag: str
    # Source tag of the screen: sc, mst, fin, calc, tpl or user.
    source: str
    # True when the value always comes from its source (default Q-S5-A08-1).
    locked: bool = False
    # True when the pack cannot be submitted while the field is empty.
    required: bool = False
    # Key of the field that makes this one required once it is filled, or "".
    needs: str = ""
    # Key of the contract clause shown beside the field, or "" (default Q-S5-A05-2).
    clause: str = ""

    @property
    def title(self) -> str:
        """Purpose:  The field's name for messages, with its SWIFT tag.
        Inputs:   none.
        Output:   for example "31D Date and place of expiry".
        Errors:   none.
        Security: none.
        Scope:    BRD S5-A08
        """
        # Tag first when there is one.
        return f"{self.tag} {self.label}".strip()


# Every field in screen order; locked ones follow default Q-S5-A08-1. A field from the sales
# contract ("sc") uses the contract reading's own key, so the screen can show the contract value.
FIELDS = (
    FieldDef("contractNo", "Contract number", "", "sc", required=True),
    FieldDef("lcForm", "Form of LC", "40A", "sc", required=True),
    FieldDef("expiry", "Date of expiry", "31D", "user", required=True),
    FieldDef("expiryPlace", "Place of expiry", "31D", "sc", required=True),
    FieldDef("applicant", "Applicant", "50", "mst", required=True),
    FieldDef("beneficiaryName", "Beneficiary name", "59", "sc", required=True),
    FieldDef("beneficiaryAddress", "Beneficiary address", "59", "sc", required=True),
    FieldDef("amount", "Currency and amount", "32B", "calc", locked=True),
    FieldDef("amountWords", "Amount in words", "", "calc", locked=True),
    FieldDef("tolerance", "Tolerance", "39A", "sc", required=True),
    FieldDef(
        "available", "Available with, by negotiation (seller's nominated bank)", "41A", "user", required=True
    ),
    FieldDef("tenor", "Drafts at", "42C", "fin", required=True),
    FieldDef("drawee", "Drawee (issuing bank)", "42A", "fin", locked=True),
    FieldDef("bankSwift", "SWIFT code of the issuing bank", "42A", "mst", required=True),
    FieldDef("partialShipment", "Partial shipments", "43P", "sc", required=True),
    FieldDef("transhipment", "Transhipment", "43T", "sc", required=True),
    FieldDef("loadPort", "Port of loading", "44E", "sc", required=True),
    FieldDef("dischargePort", "Port of discharge", "44F", "sc", required=True),
    FieldDef("latestShipment", "Latest shipment date", "44C", "sc", required=True),
    FieldDef("extensionClause", "Shipment extension clause", "", "sc", required=True),
    FieldDef("parity", "Parity (price basis)", "", "sc", required=True),
    FieldDef("goods", "Description of goods", "45A", "calc", required=True),
    FieldDef("documents", "Documents required", "46A", "mst", required=True, clause="clause.documents"),
    FieldDef("conditions", "Additional conditions", "47A", "mst", required=True, clause="clause.conditions"),
    FieldDef("charges", "Charges", "71B", "tpl", required=True, clause="clause.charges"),
    FieldDef(
        "presentation", "Period for presentation", "48", "tpl", required=True, clause="clause.presentation"
    ),
    FieldDef("confirmation", "Confirmation instructions", "49", "fin"),
    FieldDef("reimbursing", "Reimbursing bank", "53D", "fin"),
    FieldDef("reimbursingSwift", "SWIFT code of the reimbursing bank", "53D", "mst", needs="reimbursing"),
    FieldDef("advisingBank", "Advise through bank", "57D", "sc"),
    FieldDef(
        "advisingSwift", "SWIFT code of the advising or confirming bank", "57D", "mst", needs="advisingBank"
    ),
    FieldDef(
        "instructions",
        "Instructions to the paying bank",
        "78",
        "tpl",
        required=True,
        clause="clause.instructions",
    ),  # fmt: skip
    FieldDef("senderInfo", "Sender to receiver information", "72", "tpl"),
)
# Fields by key.
BY_KEY = {spec.key: spec for spec in FIELDS}
# Contract clause keys shown beside a field.
CLAUSE_KEYS = tuple(spec.clause for spec in FIELDS if spec.clause)
# Fields that hold a SWIFT code; a typed one is checked by the approver (default Q-S5-F08-1).
SWIFT_CODES = frozenset({"bankSwift", "advisingSwift", "reimbursingSwift"})
# Flag of a SWIFT code typed by hand.
TYPED_CODE = "Check this: the SWIFT code was typed on the draft and is not from the Bank Master."
# Flag of an empty field that the contract should state.
NOT_STATED = "The contract does not state this. Fill it in before the pack is submitted."
# Flag of any other empty field.
TO_FILL = "Fill this in before the pack is submitted."
# Fields set through setDeclaration, not editSwift (default Q-S5-F12-1).
DECLARED = frozenset({"expiry"})
# Where each source tag comes from, for messages.
SOURCE_NAMES = {
    "sc": "the sales contract",
    "mst": "the master data",
    "fin": "the approved allocation",
    "calc": "the calculation",
    "tpl": "the bank template",
    "user": "the draft",
}
# Hint shown next to a field: (value key, sentence) - default Q-S5-F12-1.
HINTS = {"expiry": ("expiryRule", "Contract rule: {}")}


def spec_of(key) -> FieldDef:
    """Purpose:  The field a command names by its key.
    Inputs:   key - the editSwift key.
    Output:   the field.
    Errors:   ValidationFailed when no field has that key.
    Security: OWASP A03 - only known keys select a field.
    Scope:    BRD S5-A08
    """
    # Known keys only.
    spec = BY_KEY.get(str(key))
    # Refuse anything else.
    if spec is None:
        # Plain message.
        raise ValidationFailed(code="FIELD_INVALID", message="This LC field does not exist.")
    # The field.
    return spec


def final_of(app, base: dict) -> dict:
    """Purpose:  The values of a pack after the user's changes.
    Inputs:   app - the LC application; base - the source values.
    Output:   field key to value; a change wins over the source value.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A08
    """
    # Changes win.
    return {**base, **app.overrides}


def is_filled(final: dict, key: str) -> bool:
    """Purpose:  Say whether a field has a value.
    Inputs:   final - the pack's values; key - the field key.
    Output:   True when more than spaces is there.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09
    """
    # Text without outer spaces.
    return bool(str(final.get(key, "")).strip())


def is_needed(spec: FieldDef, final: dict) -> bool:
    """Purpose:  Say whether a pack needs a field.
    Inputs:   spec - the field; final - the pack's values.
    Output:   True when the field is required, or required by another field that is filled.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09; default Q-S5-F08-1 (a named bank needs its SWIFT code)
    """
    # Always, or because of the other field.
    return spec.required or bool(spec.needs and is_filled(final, spec.needs))


def is_missing(spec: FieldDef, final: dict) -> bool:
    """Purpose:  Say whether a pack still waits for a field.
    Inputs:   spec - the field; final - the pack's values.
    Output:   True when the pack needs the field and it is empty.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09
    """
    # Needed and empty.
    return is_needed(spec, final) and not is_filled(final, spec.key)


def missing_of(app, base: dict) -> list[str]:
    """Purpose:  The required fields that are still empty on a pack.
    Inputs:   app - the LC application; base - the source values.
    Output:   field titles, in screen order.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09; defaults Q-S5-A05-2, Q-S5-F16-1
    """
    # Values after changes.
    final = final_of(app, base)
    # Required and empty.
    return [spec.title for spec in FIELDS if is_missing(spec, final)]


def field_view(app, base: dict) -> list[dict]:
    """Purpose:  Every field of a pack in the SwiftField shape.
    Inputs:   app - the LC application; base - the source values.
    Output:   list of {key, label, tag, value, source, edited, locked, required, contractValue,
              contractText, hint, flag}.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A05, S5-A07, S5-A08
    """
    # Values after changes.
    final = final_of(app, base)
    # Screen order.
    return [one_view(spec, final, base, spec.key in app.overrides) for spec in FIELDS]


def one_view(spec: FieldDef, final: dict, base: dict, edited: bool) -> dict:
    """Purpose:  One field in the SwiftField shape.
    Inputs:   spec - the field; final - values after changes; base - source values; edited - changed by hand.
    Output:   the SwiftField dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A05, S5-A08
    """
    # Contract value only for a changed contract field.
    contract = str(base.get(spec.key, "")) if edited and spec.source == "sc" else None
    # Screen shape.
    return {
        "key": spec.key,
        "label": spec.label,
        "tag": spec.tag,
        "value": str(final.get(spec.key, "")),
        "source": spec.source,
        "edited": edited,
        "locked": spec.locked,
        "required": is_needed(spec, final),
        "contractValue": contract,
        "contractText": base.get(spec.clause) or None,
        "hint": hint_of(spec, final),
        "flag": flag_of(spec, final, edited),
    }


def flag_of(spec: FieldDef, final: dict, edited: bool) -> str | None:
    """Purpose:  What the user or the approver has to look at on a field.
    Inputs:   spec - the field; final - the pack's values; edited - changed by hand.
    Output:   the sentence, or None.
    Errors:   none.
    Security: OWASP A04 - the approver sees a SWIFT code that did not come from the Bank Master.
    Scope:    BRD S5-F08, S5-F11, S5-F16; defaults Q-S5-F08-1, Q-S5-F11-1, Q-S5-F16-1
    """
    # A code typed by hand.
    if edited and spec.key in SWIFT_CODES:
        # For the approver.
        return TYPED_CODE
    # Why it is still empty.
    empty = NOT_STATED if spec.source == "sc" else TO_FILL
    # Only while the pack waits for it.
    return empty if is_missing(spec, final) else None


def hint_of(spec: FieldDef, final: dict) -> str | None:
    """Purpose:  The reference text shown next to a field, when it has one.
    Inputs:   spec - the field; final - the pack's values.
    Output:   the hint, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-F12-1
    """
    # Hint rule of the field.
    key, sentence = HINTS.get(spec.key, ("", ""))
    # The value the hint shows.
    shown = str(final.get(key, "")).strip() if key else ""
    # Only when there is something to show.
    return sentence.format(shown) if shown else None
