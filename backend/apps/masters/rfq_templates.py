"""Module: masters / RFQ wording per bank.
Each bank can have its own RFQ subject and text; without one it uses the shared template "rfq". Both
start empty: the build invents no wording, and an RFQ cannot be sent until Emami has written it.
A bank's own template is stored like every other email template, under the id "rfq_bank_<bank id>".
Scope: SOW step 4, BRD S4-W03, S4-A03, S4-M01; default Q-S4-M01-1 in docs/OPEN_QUESTIONS.md
"""

import re

from django.db.models.functions import Trim

from apps.masters.models import AppSetting, Bank

# Id of the template every bank without its own one uses.
SHARED = "rfq"
# Id of one bank's own template.
OWN = re.compile(r"rfq_bank_(\d{1,9})")
# Setting key ending of each part, and what a user calls that part.
PARTS = (("_subject_template", "the RFQ subject"), ("_body_template", "the RFQ text"))


def filled_keys() -> set[str]:
    """Purpose:  The RFQ template settings that hold a text.
    Inputs:   none.
    Output:   setting keys.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M01-1
    """
    # RFQ settings with more than spaces in them.
    rows = AppSetting.objects.filter(key__startswith=SHARED, key__endswith="_template")
    # Their keys, in one query.
    return set(rows.annotate(text=Trim("value")).exclude(text="").values_list("key", flat=True))


def gaps_of(template_id: str, filled: set[str]) -> list[str]:
    """Purpose:  The parts of one template that have no text.
    Inputs:   template_id - template id; filled - from filled_keys.
    Output:   part names, for example ["the RFQ subject"]; empty when complete.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M01-1
    """
    # Subject, then body.
    return [name for ending, name in PARTS if template_id + ending not in filled]


def template_for(bank: Bank, filled: set[str]) -> str | None:
    """Purpose:  The RFQ template a bank uses now: its own, else the shared one.
    Inputs:   bank - the bank; filled - from filled_keys.
    Output:   the template id, or None when neither is complete.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W03, S4-M01; default Q-S4-M01-1
    """
    # Chosen one first.
    for template_id in (bank.rfq_template, SHARED):
        # Complete templates only.
        if template_id and not gaps_of(template_id, filled):
            # In use.
            return template_id
    # No wording yet.
    return None


def missing_wording(bank: Bank) -> list[str]:
    """Purpose:  What is still to be written before an RFQ can go to a bank.
    Inputs:   bank - the bank.
    Output:   part names of the shared template; empty when the bank has a complete template.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-A03; default Q-S4-M01-1
    """
    # Settings with text.
    filled = filled_keys()
    # Nothing to write, or the parts of the shared template.
    return [] if template_for(bank, filled) else gaps_of(SHARED, filled)


def own_bank(template_id: str) -> Bank | None:
    """Purpose:  The bank a template id belongs to.
    Inputs:   template_id - template id.
    Output:   the bank, or None for a shared template or an unknown bank.
    Errors:   none.
    Security: OWASP A03 - digits only.
    Scope:    default Q-S4-M01-1
    """
    # Id of one bank's own template.
    match = OWN.fullmatch(template_id)
    # Its bank.
    return Bank.objects.filter(pk=int(match.group(1))).first() if match else None


def new_rows(template_id: str) -> tuple[AppSetting, AppSetting] | None:
    """Purpose:  The empty subject and body of a bank's own template, not saved yet.
    Inputs:   template_id - "rfq_bank_<bank id>".
    Output:   (subject row, body row), or None when the id names no bank.
    Errors:   none.
    Security: OWASP A03 - the same fields as the shared template.
    Scope:    default Q-S4-M01-1
    """
    # Only for a bank that exists.
    if own_bank(template_id) is None:
        # Unknown id.
        return None
    # Descriptions of the shared template; they list the fields a text may use.
    notes = dict(AppSetting.objects.filter(key__startswith=SHARED + "_").values_list("key", "description"))
    # One row per part.
    subject, body = [
        AppSetting(key=template_id + ending, value="", description=notes.get(SHARED + ending, ""))
        for ending, _name in PARTS
    ]
    # The pair.
    return subject, body


def use_own(template_id: str) -> None:
    """Purpose:  Make a bank use its own template once that is saved.
    Inputs:   template_id - the saved template's id.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M01-1
    """
    # The bank, if this is a bank's own template.
    bank = own_bank(template_id)
    # Shared templates belong to no bank.
    if bank is not None:
        # One column.
        Bank.objects.filter(pk=bank.pk).update(rfq_template=template_id)
