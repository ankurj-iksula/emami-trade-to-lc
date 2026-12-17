"""Module: lc / where each LC value comes from.
Builds the values of one LC draft from its recorded sources: the confirmed contract, the draft's own
locked tranche values (taken from the approved allocation and quote), the masters and the user's
declarations. Each value key is also a placeholder name in the bank's Word templates. Nothing is
guessed: a value with no source stays empty.
Scope: BRD S5-W04, S5-W09..S5-W12, S5-A04, S5-A05, S5-F01..S5-F22; defaults Q-S5-A04-2,
       Q-S5-A05-2, Q-S5-F02-1, Q-S5-F09-1, Q-S5-F11-1
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.extraction import review
from apps.lc.words import amount_in_words
from apps.masters.models import setting

# A supplier clause line marked for 46A or 47A, for example "46A: Commercial invoice in triplicate".
CLAUSE_TAG = re.compile(r"^\s*(46A|47A)\s*[:.\-]?\s*", re.IGNORECASE)


@dataclass(frozen=True)
class Context:
    """Everything the value getters read for one LC draft."""

    # The LC application.
    app: object
    # Its trade.
    trade: object
    # Confirmed contract values by key.
    contract: dict
    # Supplier clauses split into 46A and 47A.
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


def split_clause(line: str) -> tuple[str, str]:
    """Purpose:  Say which SWIFT field one supplier clause line belongs to.
    Inputs:   line - one line of the Supplier Master clauses.
    Output:   ("46A" or "47A", clause text); an unmarked line is an additional condition (47A).
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F22; default Q-S5-A05-2
    """
    # Marked lines name their field.
    match = CLAUSE_TAG.match(line)
    # Unmarked lines are additional conditions.
    return (match.group(1).upper(), line[match.end() :].strip()) if match else ("47A", line.strip())


def clause_lines(supplier) -> list[str]:
    """Purpose:  The non-empty lines of a supplier's standard clauses.
    Inputs:   supplier - the Supplier Master row or None.
    Output:   the lines; empty when the supplier has none.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F22
    """
    # No supplier, no clauses.
    text = supplier.standard_clauses if supplier else ""
    # Non-empty lines only.
    return [line for line in text.splitlines() if line.strip()]


def clauses_of(supplier) -> dict[str, str]:
    """Purpose:  The supplier's standard clauses split into 46A and 47A.
    Inputs:   supplier - the Supplier Master row or None.
    Output:   {"46A": text, "47A": text}; empty texts when the supplier has none.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W12, S5-D10, S5-F22; default Q-S5-A05-2
    """
    # Both fields start empty.
    found = {"46A": [], "47A": []}
    # Sort each line into its field.
    for tag, text in map(split_clause, clause_lines(supplier)):
        # Keep its order.
        found[tag].append(text)
    # One text per field.
    return {tag: "\n".join(texts) for tag, texts in found.items()}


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
# Trade columns copied from the same confirmed contract, used when the reading has no value.
FALLBACKS = {
    "contractNo": lambda c: c.trade.contract_reference,
    "beneficiaryName": lambda c: c.trade.seller_name,
    "tolerance": lambda c: c.trade.tolerance,
    "loadPort": lambda c: c.trade.load_port,
    "dischargePort": lambda c: c.trade.discharge_port,
    "commodity": lambda c: c.trade.commodity,
    "origin": lambda c: c.trade.origin,
    "parity": lambda c: c.trade.basis,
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
    parts = (head, price, contract_value(ctx, "parity"), f"origin {origin}" if origin else "")
    # One line.
    return ", ".join(part for part in parts if part)


def bank_text(bank) -> str:
    """Purpose:  The issuing bank with its SWIFT code from the Bank Master (42A).
    Inputs:   bank - the Bank Master row.
    Output:   "Name - Branch (SWIFT)" without empty parts.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F07, S5-F08
    """
    # Name and branch.
    name = str(bank)
    # SWIFT code only when known.
    return f"{name} ({bank.swift_code})" if bank.swift_code else name


# Other value getters by key; each key is also a Word template placeholder.
GETTERS = {
    "expiry": lambda c: iso(c.app.expiry_date),
    "applicant": lambda c: setting("lc_applicant"),
    "amount": lambda c: f"{c.app.currency} {money(c.app.amount)}",
    "amountWords": lambda c: amount_in_words(c.app.amount, c.app.currency),
    "tenor": lambda c: f"{c.app.tenor_days} days" if c.app.tenor_days else "",
    "drawee": lambda c: bank_text(c.app.bank),
    "latestShipment": lambda c: iso(c.app.latest_shipment_date) or c.contract.get("latestShipment", ""),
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
    "fema": lambda c: "Yes" if c.app.fema_confirmed else "",
    "ogl": lambda c: c.app.ogl_status,
    "insuranceValue": lambda c: money(c.app.insurance_value),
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
    # Contract values by their own keys.
    values = {key: contract_value(ctx, key) for key in CONTRACT_KEYS}
    # Then every other getter, as text.
    return values | {key: str(getter(ctx) or "") for key, getter in GETTERS.items()}
