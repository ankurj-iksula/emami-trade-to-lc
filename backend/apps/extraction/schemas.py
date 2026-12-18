"""Module: extraction / field lists per document kind.
The fields the AI service must read from each kind of document, in screen order and group.
Changing what is extracted is a change to this table only. Labels also serve as the local
stand-in's search words.
Scope: SOW step 1 (TC fields), step 2 (contract fields), step 3 (vessel fields), step 4 (quote fields)
"""

from dataclasses import dataclass

from apps.mailbox.models import DocumentKind


@dataclass(frozen=True)
class FieldSpec:
    """One field to extract."""

    # Stable key, for example contract_no.
    key: str
    # Label on screen and in the AI instruction.
    label: str
    # Screen group.
    group: str
    # Other words the document may use for the label.
    synonyms: tuple[str, ...] = ()


# Step 1: Trade Confirmation (fields shown in the Step 1 screen of the prototype).
TRADE_CONFIRMATION = (
    FieldSpec("contract_no", "Contract No", "Reference", ("Contract Ref", "Reference")),
    FieldSpec("trade_date", "Date", "Reference", ("Trade Date",)),
    FieldSpec("seller", "Seller", "Parties"),
    FieldSpec("seller_address", "Seller Address", "Parties"),
    FieldSpec("buyer", "Buyer", "Parties"),
    FieldSpec("broker", "Broker", "Parties"),
    FieldSpec("commodity", "Commodity", "Commercial", ("Product", "Goods", "Description of Goods")),
    FieldSpec("quantity", "Quantity", "Commercial", ("Qty",)),
    FieldSpec("tolerance", "Tolerance", "Commercial"),
    FieldSpec("origin", "Origin", "Commercial", ("Country of Origin",)),
    FieldSpec("price", "Price", "Commercial"),
    FieldSpec("payment_terms", "Payment Terms", "Commercial", ("Payment",)),
    FieldSpec("shipment_window", "Shipment", "Commercial", ("Shipment Window", "Shipment Period")),
    FieldSpec("commission", "Commission", "Commercial"),
    FieldSpec("quality_spec", "Quality Spec", "Commercial", ("Quality", "Remarks")),
)

# Step 2: Sales Contract (trade, logistics, finance, legal and quantity fields).
SALES_CONTRACT = (
    FieldSpec("contractNo", "Contract number", "Trade", ("Contract No", "Contract Number")),
    FieldSpec("commodity", "Commodity", "Trade", ("Product", "Goods", "Description of Goods")),
    FieldSpec("quality", "Quality", "Trade", ("Quality Spec", "Specification")),
    FieldSpec("origin", "Origin", "Trade", ("Country of Origin",)),
    FieldSpec("quantity", "Quantity", "Quantity"),
    FieldSpec("tolerance", "Tolerance", "Quantity"),
    FieldSpec("price", "Price", "Finance"),
    FieldSpec("parity", "Parity (price basis)", "Logistics", ("Parity (Basis)", "Parity", "Basis")),
    FieldSpec("payment", "Payment terms", "Finance", ("Payment Terms", "Payment")),
    FieldSpec("beneficiaryName", "Beneficiary name", "Trade", ("Beneficiary", "Seller")),
    FieldSpec("beneficiaryAddress", "Beneficiary address", "Trade", ("Seller Address",)),
    FieldSpec("loadPort", "Load port", "Logistics", ("Port of Load", "Loading Port")),
    FieldSpec("dischargePort", "Discharge port", "Logistics", ("Port of Discharge", "Destination")),
    FieldSpec(
        "shipmentFrom", "Shipment from", "Logistics", ("Shipment Window", "Shipment Period", "Shipment")
    ),
    FieldSpec("latestShipment", "Latest shipment date", "Logistics", ("Latest Shipment",)),
    FieldSpec("extensionClause", "Shipment extension clause", "Logistics", ("Extension",)),
    FieldSpec("partialShipment", "Partial shipment", "Logistics", ("Partial Shipments",)),
    FieldSpec("transhipment", "Transhipment", "Logistics"),
    FieldSpec("lcForm", "LC form", "Finance", ("Form of LC",)),
    FieldSpec("advisingBank", "Advising or confirming bank", "Finance", ("Advising Bank", "Confirming Bank")),
    FieldSpec("expiryRule", "LC expiry rule", "Finance", ("LC Expiry", "Expiry")),
    FieldSpec("expiryPlace", "Place of expiry", "Finance", ("Expiry Place",)),
    FieldSpec("lcAmountTolerance", "LC amount and tolerance", "Finance", ("LC Amount",)),
    FieldSpec("arbitration", "Arbitration", "Legal"),
    FieldSpec("law", "Governing law", "Legal", ("Law",)),
    # Clauses kept as text (Q-S2-F03-1); Step 5 copies them into the LC draft.
    FieldSpec("clause.lcDeadline", "LC opening deadline", "Clauses", ("LC Deadline", "LC to be opened by")),
    FieldSpec("clause.insurance", "Insurance clause", "Clauses", ("Insurance",)),
    FieldSpec(
        "clause.discharge", "Discharge rate and demurrage", "Clauses", ("Discharge Rate", "Demurrage Terms")
    ),
    FieldSpec("clause.documents", "Documents required", "Clauses", ("Shipping Documents", "Documents")),
    FieldSpec("clause.conditions", "Additional conditions", "Clauses", ("Special Conditions",)),
    FieldSpec("clause.presentation", "Presentation period", "Clauses", ("Period of Presentation",)),
    FieldSpec("clause.charges", "Bank charges", "Clauses", ("LC Charges", "Banking Charges")),
    FieldSpec("clause.instructions", "Instructions to the bank", "Clauses", ("Bank Instructions",)),
)

# Step 3: vessel nomination and Q88.
VESSEL_NOMINATION = (
    FieldSpec("vessel_name", "Vessel Name", "Vessel", ("Vessel", "MV", "M/T")),
    FieldSpec("imo_number", "IMO Number", "Vessel", ("IMO",)),
    FieldSpec("contract_no", "Contract Ref", "Link", ("Contract No", "Contract")),
    FieldSpec("flag", "Flag", "Vessel"),
    FieldSpec("built_year", "Year Built", "Vessel", ("Built",)),
    FieldSpec("dwt", "DWT", "Vessel", ("Deadweight",)),
    FieldSpec("cargo_capacity_m3", "Cargo Capacity (m3)", "Vessel", ("Cargo Capacity", "Capacity")),
    FieldSpec("classification_society", "Classification Society", "Compliance", ("Class",)),
    FieldSpec(
        "insurance_status", "P&I insurance", "Compliance", ("Insurance / P&I", "P&I", "P&I Club", "Insurance")
    ),
    FieldSpec(
        "hm_insurance",
        "Hull and machinery insurance",
        "Compliance",
        ("Hull & Machinery", "Hull and Machinery", "H&M"),
    ),
    FieldSpec("last_drydock", "Last Drydock", "Compliance", ("Drydock",)),
    FieldSpec("sire_last", "Last SIRE Inspection", "Compliance", ("SIRE",)),
    FieldSpec("discharge_port", "Discharge Port", "Voyage", ("Port of Discharge",)),
    FieldSpec("eta", "ETA", "Voyage"),
    FieldSpec("demurrage", "Demurrage Rate (USD per day)", "Voyage", ("Demurrage", "Demurrage Rate")),
)

# Step 3: follow-up emails (discharge, ETA, ETD).
VESSEL_UPDATE = (
    FieldSpec("vessel_name", "Vessel Name", "Vessel", ("Vessel", "MV", "M/T")),
    FieldSpec("event_kind", "Update Type", "Event", ("Update",)),
    FieldSpec("event_date", "Date", "Event", ("ETA", "ETD", "Discharge Date")),
    FieldSpec("quantity_mt", "Discharged Quantity (MT)", "Event", ("Discharged Quantity", "Quantity")),
    FieldSpec("port", "Port", "Event"),
)

# Step 4: bank reply to the RFQ.
BANK_QUOTE = (
    FieldSpec("bank_name", "Bank Name", "Bank", ("Bank",)),
    FieldSpec("contract_no", "Contract Ref", "Link", ("Contract No", "Contract")),
    FieldSpec("funding_code", "Funding Code", "Quote"),
    FieldSpec("confirmation_cost_pct", "Confirmation Cost (% p.a.)", "Quote", ("Confirmation Cost",)),
    FieldSpec("tenor_days", "Tenor (days)", "Quote", ("Tenor",)),
    FieldSpec("margin_bps", "Margin / Spread (bps)", "Quote", ("Margin", "Spread")),
    FieldSpec("reference_rate", "Reference Rate", "Quote", ("Benchmark",)),
    FieldSpec("valid_until", "Quote Validity", "Quote", ("Valid Until", "Validity")),
    FieldSpec("quote_currency", "Quote Currency", "Quote", ("Currency",)),
    FieldSpec(
        "charges",
        "Handling or Minimum Charges",
        "Quote",
        (
            "Handling Charges",
            "Handling Charge",
            "Minimum Charges",
            "Minimum Charge",
            "Charges",
        ),
    ),  # fmt: skip
)

# Kind to field list; OTHER has none and is never extracted.
FIELDS_BY_KIND: dict[str, tuple[FieldSpec, ...]] = {
    DocumentKind.TRADE_CONFIRMATION: TRADE_CONFIRMATION,
    DocumentKind.SALES_CONTRACT: SALES_CONTRACT,
    DocumentKind.VESSEL_NOMINATION: VESSEL_NOMINATION,
    DocumentKind.VESSEL_UPDATE: VESSEL_UPDATE,
    DocumentKind.BANK_QUOTE: BANK_QUOTE,
}


def fields_for(kind: str) -> tuple[FieldSpec, ...]:
    """Purpose:  Give the field list for a document kind.
    Inputs:   kind - a DocumentKind value.
    Output:   the field specs, or an empty tuple for kinds that are not extracted.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Unknown kinds have nothing to extract.
    return FIELDS_BY_KIND.get(kind, ())
