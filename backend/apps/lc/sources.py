"""Module: lc / where each LC value comes from.
Builds the values of one LC draft from its recorded sources: the confirmed contract, the draft's own
locked tranche values (taken from the approved allocation and quote), the masters and the user's
declarations. Each value key is also a placeholder name in the bank's Word templates. Nothing is
guessed: a value with no source stays empty.
Scope: BRD S5-W04, S5-W09..S5-W12, S5-A04, S5-A05, S5-F01..S5-F22; defaults Q-S5-A04-2,
       Q-S5-A05-2, Q-S5-F02-1, Q-S5-F09-1, Q-S5-F11-1
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.extraction import review
from apps.lc.banks import swift_of
from apps.lc.fields import CLAUSE_KEYS
from apps.lc.words import amount_in_words
from apps.masters.clauses import entries
from apps.masters.models import setting
from apps.trades.values import date_window


@dataclass(frozen=True)
class Context:
    """Everything the value getters read for one LC draft."""

    # The LC application.
    app: object
    # Its trade.
    trade: object
    # Confirmed contract values by key.
    contract: dict
    # Supplier lists for 46A and 47A.
    clauses: dict


def money(value) -> str:
    """Purpose:  An amount with thousands separators and two decimals.
    Inputs:   value - a Decimal or None.
    Output:   for example "1,174,000.00"; "" for None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F09
    """
    # Empty stays empty.
    return "" if value is None else f"{Decimal(value):,.2f}"


def quantity_text(value) -> str:
    """Purpose:  A quantity with thousands separators and no trailing zeros.
    Inputs:   value - a Decimal or None.
    Output:   for example "1,000" or "1,000.5"; "" for None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F03
    """
    # Three decimals, then trailing zeros and point removed.
    return "" if value is None else f"{Decimal(value):,.3f}".rstrip("0").rstrip(".")


def iso(day: date | None) -> str:
    """Purpose:  A date as an ISO text.
    Inputs:   day - a date or None.
    Output:   "YYYY-MM-DD"; "" for None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F11
    """
    # Empty stays empty.
    return day.isoformat() if day else ""


def clauses_of(supplier) -> dict[str, str]:
    """Purpose:  The supplier's documents required (46A) and additional conditions (47A).
    Inputs:   supplier - the Supplier Master row or None.
    Output:   {"46A": text, "47A": text}, one entry per line; empty texts when the supplier has none.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W12, S5-D10, S5-F22; default Q-S5-A05-2
    """
    # No supplier, no lists.
    if supplier is None:
        # Both empty.
        return {"46A": "", "47A": ""}
    # Each field from its own list.
    return {
        "46A": "\n".join(entries(supplier.documents_46a)),
        "47A": "\n".join(entries(supplier.conditions_47a)),
    }


def bank_wording(bank) -> dict[str, str]:
    """Purpose:  The bank's own text for fields 48, 71B and 78, where the Bank Master has it.
    Inputs:   bank - the Bank Master row.
    Output:   field key to text; a field the bank has no text for is left out, so it stays as before.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (bank template fields 48, 71B and 78); BRD S5-A05
    """
    # Field key and the bank's text.
    texts = {
        "presentation": bank.presentation_48,
        "charges": bank.charges_71b,
        "instructions": bank.instructions_78,
    }
    # Filled ones only.
    return {key: text.strip() for key, text in texts.items() if text.strip()}


def contract_values(trade) -> dict[str, str]:
    """Purpose:  The confirmed values of the trade's sales contract, by the contract reading's keys.
    Inputs:   trade - the trade.
    Output:   key to value (contractNo, beneficiaryName, partialShipment and so on); empty when
              there is no contract reading.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W01, S5-W04
    """
    # One contract per trade, if any.
    contract = getattr(trade, "contract", None)
    # Values through the review engine.
    return review.values_of(contract.extraction) if contract and contract.extraction else {}


# Contract reading keys used on the LC; each is also a Word template placeholder.
CONTRACT_KEYS = (
    "contractNo", "lcForm", "expiryPlace", "expiryRule", "beneficiaryName", "beneficiaryAddress",
    "tolerance", "partialShipment", "transhipment", "loadPort", "dischargePort", "advisingBank",
    "commodity", "quality", "origin", "parity", "extensionClause",
)  # fmt: skip
# Trade columns copied from the same confirmed contract, used when the reading has no value. Parity and
# the extension clause have none: a term the contract does not state stays empty (Q-S5-F16-1).
FALLBACKS = {
    "contractNo": lambda c: c.trade.contract_reference,
    "beneficiaryName": lambda c: c.trade.seller_name,
    "tolerance": lambda c: c.trade.tolerance,
    "loadPort": lambda c: c.contract.get("origin", "") if c.contract else c.trade.load_port,
    "dischargePort": lambda c: c.trade.discharge_port,
    "commodity": lambda c: c.trade.commodity,
    "origin": lambda c: c.trade.origin,
}


def contract_value(ctx: Context, key: str) -> str:
    """Purpose:  One confirmed contract value, from the reading or the trade column it was copied to.
    Inputs:   ctx - the draft context; key - a contract reading key.
    Output:   the value; "" when the contract does not state it.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W04, S5-F01..S5-F16
    """
    # Reading first, then the trade column, else empty.
    return ctx.contract.get(key) or FALLBACKS.get(key, lambda _c: "")(ctx)


def drafted(ctx: Context, key: str) -> str:
    """Purpose:  A contract value as it stands on the draft.
    Inputs:   ctx - the draft context; key - a field key.
    Output:   the user's change, else the contract value.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A08, S5-F08, S5-F16
    """
    # A change on the draft wins.
    return ctx.app.overrides.get(key) or contract_value(ctx, key)


def last_shipment_day(contract: dict) -> date | None:
    """Purpose:  The last day of the contract's shipment period.
    Inputs:   contract - the contract values.
    Output:   the day, or None when the contract states none that can be read.
    Errors:   none.
    Security: none; never taken from the Trade Confirmation.
    Scope:    BRD S5-F11; default Q-S5-F11-1
    """
    # The last day of a date or a period.
    return date_window(contract.get("latestShipment", ""))[1]


def goods(ctx: Context) -> str:
    """Purpose:  Description of goods (45A): commodity, tranche quantity, price, parity and origin.
    Inputs:   ctx - the draft context.
    Output:   the description; empty parts are left out.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F02; default Q-S5-F02-1
    """
    # Trade and draft.
    trade, app = ctx.trade, ctx.app
    # Price only when the contract gives one.
    price = f"at {trade.currency} {money(trade.price_per_mt)} per MT" if trade.price_per_mt else ""
    # Origin as written.
    origin = contract_value(ctx, "origin")
    # Parts in the order of past drafts.
    head = f"{quantity_text(app.quantity_mt)} MT {contract_value(ctx, 'commodity')}".strip()
    # Joined, without empty parts.
    parts = (head, price, drafted(ctx, "parity"), f"origin {origin}" if origin else "")
    # One line.
    return ", ".join(part for part in parts if part)


def tenor_text(days: int | None) -> str:
    """Purpose:  The tenor for field 42C.
    Inputs:   days - usance days, 0 at sight, None when not known.
    Output:   the text.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F08; decision D31 (days count from the bill of lading)
    """
    # Not known.
    if days is None:
        # Empty field.
        return ""
    # Usance or sight.
    return f"{days} days from BL date" if days else "At sight"


def bank_text(app) -> str:
    """Purpose:  The issuing bank with its SWIFT code (42A).
    Inputs:   app - the LC application.
    Output:   "Name - Branch (SWIFT)" without empty parts; a code typed on the draft wins.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F07, S5-F08
    """
    # Typed on the draft, else the Bank Master's.
    code = app.overrides.get("bankSwift") or app.bank.swift_code
    # SWIFT code only when known.
    return f"{app.bank} ({code})" if code else str(app.bank)


# Other value getters by key; each key is also a Word template placeholder.
GETTERS = {
    "expiry": lambda c: iso(c.app.expiry_date),
    "applicant": lambda c: setting("lc_applicant"),
    "amount": lambda c: f"{c.app.currency} {money(c.app.amount)}" if c.app.amount else "",
    "amountWords": lambda c: amount_in_words(c.app.amount, c.app.currency) if c.app.amount else "",
    "tenor": lambda c: tenor_text(c.app.tenor_days),
    "drawee": lambda c: bank_text(c.app),
    "latestShipment": lambda c: iso(last_shipment_day(c.contract)) or c.contract.get("latestShipment", ""),
    "goods": goods,
    "documents": lambda c: c.clauses["46A"],
    "conditions": lambda c: c.clauses["47A"],
    "quantity": lambda c: quantity_text(c.app.quantity_mt),
    "price": lambda c: money(c.trade.price_per_mt),
    "currency": lambda c: c.app.currency,
    "fundingCode": lambda c: c.app.funding_code,
    "confirmationCost": lambda c: (
        "" if c.app.confirmation_pct is None else f"{c.app.confirmation_pct} percent"
    ),
    "vesselName": lambda c: c.app.vessel_name,
    "imoNumber": lambda c: c.app.vessel_imo,
    "bankName": lambda c: c.app.bank.name,
    "bankBranch": lambda c: c.app.bank.branch,
    "bankSwift": lambda c: c.app.bank.swift_code,
    "advisingSwift": lambda c: swift_of(drafted(c, "advisingBank")),
    "reimbursingSwift": lambda c: swift_of(drafted(c, "reimbursing")),
    "fema": lambda c: "Yes" if c.app.fema_confirmed else "",
    "ogl": lambda c: c.app.ogl_status,
    "insuranceValue": lambda c: money(c.app.insurance_value),
    "hsCode": lambda c: getattr(c.trade.commodity_master, "hs_code", ""),
}


def live_values(app) -> dict[str, str]:
    """Purpose:  Every value of one LC draft, read from its sources now.
    Inputs:   app - the LC application.
    Output:   key to text; empty text where a source has no value.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A04, S5-A05
    """
    # Sources read once.
    ctx = Context(app, app.trade, contract_values(app.trade), clauses_of(app.trade.supplier))
    # Contract values by their own keys, with the clause texts shown beside the draft's own.
    values = {key: contract_value(ctx, key) for key in CONTRACT_KEYS + CLAUSE_KEYS}
    # Then every other getter, as text.
    values |= {key: str(getter(ctx) or "") for key, getter in GETTERS.items()}
    # Then the bank's own text for 48, 71B and 78.
    return values | bank_wording(app.bank)
