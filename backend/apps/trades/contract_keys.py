"""Module: trades / sales contract keys.
The contract is read into the 25 keys the screens and the LC draft use (CONTRACT_KEYS in the
frontend). The TC has fewer, differently named keys. This module maps between them: which TC term is
compared with which contract term, and which contract term is copied onto the trade on approval.
Contract terms the TC does not have are shown on the contract terms card, not compared.
Scope: BRD S2-A02, S2-W05, S5-F01; default Q4
"""

# TC key -> contract key of the six compared terms (Q-S2-F01-1), in screen order. The quantity is
# compared with its tolerance; the other values are shown on their own records, not compared.
TC_TO_CONTRACT = {
    "quantity": "quantity",
    "price": "price",
    "shipment_window": "shipment",
    "payment_terms": "payment",
    "quality_spec": "quality",
    "origin": "origin",
}
# Contract key -> key the trade copier understands (apps/trades/apply.py).
CONTRACT_TO_TRADE = {
    "beneficiaryName": "seller",
    "commodity": "commodity",
    "quality": "quality_spec",
    "origin": "origin",
    "quantity": "quantity",
    "tolerance": "tolerance",
    "price": "price",
    "parity": "basis",
    "payment": "payment_terms",
    "loadPort": "load_port",
    "dischargePort": "discharge_port",
    "shipment": "shipment_window",
}
# Label of the shipment period, which joins two contract terms.
SHIPMENT_LABEL = "Shipment period"


def with_shipment(values: dict[str, str]) -> dict[str, str]:
    """Purpose:  Add the joined shipment period ("from - latest") to contract values.
    Inputs:   values - contract values by key.
    Output:   a new dict with "shipment" added.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A02
    """
    # The two parts that are present.
    parts = [values.get("shipmentFrom", ""), values.get("latestShipment", "")]
    # Joined.
    return values | {"shipment": " - ".join(part for part in parts if part)}


def with_tolerance(values: dict[str, str]) -> dict[str, str]:
    """Purpose:  Put the tolerance behind the quantity, for the comparison only.
    Inputs:   values - TC or contract values; both use the keys quantity and tolerance.
    Output:   a new dict whose quantity reads "5,000 MT, 2% seller's option".
    Errors:   none.
    Security: none.
    Scope:    default Q-S2-F01-1
    """
    # Amount and tolerance that are present.
    parts = [values.get("quantity", ""), values.get("tolerance", "")]
    # Joined; a tolerance with no quantity is not a quantity.
    return values | {"quantity": ", ".join(part for part in parts if part) if parts[0] else ""}


def tc_as_contract(tc_values: dict[str, str]) -> dict[str, str]:
    """Purpose:  TC values renamed to the contract keys they are compared with.
    Inputs:   tc_values - TC values by TC key.
    Output:   values by contract key (only compared terms).
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A02
    """
    # Renamed.
    return {sc_key: tc_values.get(tc_key, "") for tc_key, sc_key in TC_TO_CONTRACT.items()}


def compare_labels(labels: dict[str, str]) -> dict[str, str]:
    """Purpose:  Labels of the compared terms, in comparison order.
    Inputs:   labels - contract labels by key.
    Output:   labels by contract key, compared terms only.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A02
    """
    # Contract label, or the shipment label for the joined term.
    return {key: labels.get(key, SHIPMENT_LABEL) for key in TC_TO_CONTRACT.values()}


def trade_values(contract_values: dict[str, str]) -> dict[str, str]:
    """Purpose:  Contract values renamed for the trade copier.
    Inputs:   contract_values - values by contract key.
    Output:   values by copier key.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A05
    """
    # Joined shipment first, then renamed.
    joined = with_shipment(contract_values)
    # Only terms the copier knows.
    return {copier: joined[key] for key, copier in CONTRACT_TO_TRADE.items() if joined.get(key)}
