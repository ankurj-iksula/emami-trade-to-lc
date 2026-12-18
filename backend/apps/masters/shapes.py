"""Module: masters / master data screen shapes.
Turns master rows into the Supplier, Bank, Commodity, Port and Vessel shapes of
frontend/src/api/types.ts. A value the tables do not store comes back null (or empty for plain text
fields the screens always show); nothing is invented.
Scope: SOW step 5 (Supplier Master, Bank Master), step 3 (vessels), steps 1-2 (commodities, ports)
"""

from functools import partial

from django.db.models import Count

from apps.masters.clauses import entries, joined_clauses
from apps.masters.models import Bank, BankTemplate, Commodity, Port, Supplier, Vessel
from apps.masters.rfq_templates import filled_keys, template_for

# Dollars in one million.
MILLION = 1_000_000


def million(value) -> float | None:
    """Purpose:  A dollar amount in millions, or None.
    Inputs:   value - Decimal or None.
    Output:   float millions or None.
    Errors:   none.
    Security: none.
    Scope:    Bank.limitM
    """
    # Empty stays empty.
    return None if value is None else float(value) / MILLION


def supplier_view(row: Supplier) -> dict:
    """Purpose:  One supplier in the Supplier shape.
    Inputs:   row - supplier with preferred banks prefetched and a "trade_count" annotation.
    Output:   the Supplier dict; with no stored short name, the first word of the name.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Supplier Master)
    """
    # Screen shape.
    return {
        "id": str(row.pk),
        "name": row.name,
        "short": row.short_name or row.name.split()[0],
        "address": row.address,
        "country": row.country,
        "banks": [str(bank.pk) for bank in row.preferred_banks.all()],
        "lcType": row.preferred_lc_type or None,
        "trades": getattr(row, "trade_count", 0),
        "status": "Active" if row.is_active else "Draft",
    } | lists_view(row)


def lists_view(row: Supplier) -> dict:
    """Purpose:  A supplier's 46A and 47A lists, and both as the single clause list of older screens.
    Inputs:   row - the supplier.
    Output:   {documents, conditions, clauses}; clauses holds the documents marked 46A, then the conditions.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Supplier Master, fields 46A and 47A)
    """
    # One entry per stored line.
    documents, conditions = entries(row.documents_46a), entries(row.conditions_47a)
    # Screen shape.
    return {
        "documents": documents,
        "conditions": conditions,
        "clauses": joined_clauses(documents, conditions),
    }


def iso_day(value) -> str | None:
    """Purpose:  A stored date as ISO text, or None.
    Inputs:   value - date or None.
    Output:   "YYYY-MM-DD" or None.
    Errors:   none.
    Security: none.
    Scope:    master data
    """
    # Empty stays empty.
    return None if value is None else value.isoformat()


def template_view(row: BankTemplate) -> dict:
    """Purpose:  One bank document template in the BankTemplate shape.
    Inputs:   row - the template row.
    Output:   {id, name, kind, fileName, updatedAt}.
    Errors:   none.
    Security: the storage path is never sent.
    Scope:    SOW step 5 (bank document set, P-M04)
    """
    # File name as uploaded, else the admin file's base name.
    name = row.file_name or (row.template_file.name.rsplit("/", 1)[-1] if row.template_file else "")
    # Screen shape.
    return {
        "id": str(row.pk),
        "name": row.document_name,
        "kind": row.kind,
        "fileName": name,
        "updatedAt": row.updated_at.isoformat(timespec="minutes") if hasattr(row, "updated_at") else "",
    }


def initials(name: str) -> str:
    """Purpose:  A short bank name made from its full name, for example UBI for Union Bank of India.
    Inputs:   name - the bank's full name.
    Output:   the capital initials of its words, or the name itself when it has one word.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Bank Master)
    """
    # Words that start with a capital letter ("of" and "the" are left out).
    words = [word for word in name.replace(",", " ").split() if word[:1].isupper()]
    # One word stays whole.
    return "".join(word[0] for word in words) if len(words) > 1 else name


def bank_short(row: Bank) -> str:
    """Purpose:  The short name of a bank: the stored one, else its initials.
    Inputs:   row - the bank.
    Output:   the short name.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Bank Master)
    """
    # Stored short name wins.
    return row.short_name or initials(row.name)


def bank_view(row: Bank, filled: set[str] | None = None) -> dict:
    """Purpose:  One bank in the Bank shape.
    Inputs:   row - bank with templates prefetched; filled - rfq_templates.filled_keys for a list of banks.
    Output:   the Bank dict; with no stored short name, the name's initials; amount used is null;
              rfqTemplateId is the RFQ template in use (own or shared), null while no wording is written.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4 (RFQ), step 5 (Bank Master, document set)
    """
    # Active templates in pack order.
    templates = [template_view(item) for item in row.templates.all() if item.is_active]
    # Screen shape; every bank row is an issuing bank branch (model definition).
    return {
        "id": str(row.pk),
        "name": row.name,
        "short": bank_short(row),
        "swift": row.swift_code,
        "branch": row.branch or None,
        "email": row.rfq_email,
        "role": "Issuing",
        "rfqTemplateId": template_for(row, filled_keys() if filled is None else filled),
        "templates": templates,
        "limitM": million(row.limit_usd),
        "usedM": None,
        "bankText": bank_text_view(row),
    }


def bank_text_view(row: Bank) -> dict:
    """Purpose:  The bank's own wording for LC fields 48, 71B and 78.
    Inputs:   row - the bank.
    Output:   {presentation, charges, instructions}; empty text means not set.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (Bank Master, bank template text)
    """
    # Screen shape.
    return {
        "presentation": row.presentation_48,
        "charges": row.charges_71b,
        "instructions": row.instructions_78,
    }


def commodity_view(row: Commodity) -> dict:
    """Purpose:  One commodity in the Commodity shape.
    Inputs:   row - the commodity.
    Output:   the Commodity dict; the short code is not stored, so it is empty.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2
    """
    # Screen shape.
    return {
        "id": str(row.pk),
        "code": "",
        "hs": row.hs_code or None,
        "name": row.description,
        "origins": row.common_origins or None,
        "spec": row.quality_spec or None,
    }


def port_view(row: Port) -> dict:
    """Purpose:  One port in the Port shape.
    Inputs:   row - the port.
    Output:   the Port dict; the country is not stored, so it is empty.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 2-3, 5
    """
    # Screen shape; a port used both ways shows its full label.
    return {
        "id": str(row.pk),
        "name": row.name,
        "code": row.code or None,
        "country": "",
        "type": row.get_kind_display(),
        "draft": None if row.max_draft_m is None else float(row.max_draft_m),
        "isps": row.is_isps,
    }


def vessel_view(row: Vessel) -> dict:
    """Purpose:  One vessel in the Vessel shape.
    Inputs:   row - the vessel.
    Output:   the Vessel dict; particulars the table does not store are null.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3
    """
    # Stored particulars.
    stored = {
        "imo": row.imo_number,
        "name": row.name,
        "flag": row.flag,
        "built": row.built_year,
        "dwt": row.dwt,
        "tankCbm": row.capacity_m3,
        "cls": row.classification_society or None,
        "pi": row.pi_cover or None,
        "drydock": iso_day(row.last_drydock),
        "sire": iso_day(row.sire_last),
        "extra": [["War risk cover", row.war_risk]] if row.war_risk else [],
        "last3": [],
    }
    # Everything else is not stored.
    return dict.fromkeys(VESSEL_UNSTORED) | stored


# Vessel fields of the screen shape the table does not store.
VESSEL_UNSTORED = (
    "draft", "inClass", "piIG", "coating", "isps", "sanctions", "cleanLast3", "owner",
    "priorNames", "piCover", "tradesWithEmami", "pump", "loa", "heating",
)  # fmt: skip


def all_masters() -> dict:
    """Purpose:  Every master list in the Masters shape.
    Inputs:   none.
    Output:   {suppliers, banks, commodities, ports, vessels}.
    Errors:   none.
    Security: none.
    Scope:    contract masters() -> GET /api/masters
    """
    # Suppliers with their banks and trade counts.
    suppliers = Supplier.objects.prefetch_related("preferred_banks").annotate(trade_count=Count("trades"))
    # One fixed query per list.
    lists = {
        "suppliers": suppliers,
        "banks": Bank.objects.prefetch_related("templates"),
        "commodities": Commodity.objects.all(),
        "ports": Port.objects.all(),
        "vessels": Vessel.objects.all(),
    }
    # The RFQ texts are read once for all banks.
    views = VIEWS | {"banks": partial(bank_view, filled=filled_keys())}
    # Screen shape of each list.
    return {kind: [views[kind](row) for row in rows] for kind, rows in lists.items()}


# Shape builder of each master kind, for answers to a save.
VIEWS = {
    "suppliers": supplier_view,
    "banks": bank_view,
    "commodities": commodity_view,
    "ports": port_view,
    "vessels": vessel_view,
}
