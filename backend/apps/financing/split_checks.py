"""Module: financing / checks of the bank split.
With one vessel the bank split totals the contract quantity within its tolerance, always. With more
vessels each request has its own quantity (setVesselQuantity): its bank split totals that quantity,
and the requests together stay within the contract quantity plus the tolerance. One function
(split_open) is used by submission and by approval.
Scope: SOW step 4, BRD S4-W02, S4-W06, S4-F02, S4-F09, S4-A02, S4-A06, S4-M04;
       defaults Q9, Q-S4-A02-1, Q-S4-F03-1, Q-S4-F08-1 in docs/OPEN_QUESTIONS.md
"""

from decimal import Decimal

from apps.core.engines.commands import refuse
from apps.financing.allocation import mt, qty_of
from apps.financing.models import FinancingRequest
from apps.financing.quote_checks import quote_reasons
from apps.financing.records import allocated_total, live_requests, open_request
from apps.trades.models import Trade
from apps.trades.values import first_number

# Said when the contract quantity is not known.
NO_QUANTITY = "The contract quantity is not known, so the bank split cannot be checked."


def band(trade: Trade) -> tuple[Decimal, Decimal] | None:
    """Purpose:  The allowed split total: contract quantity plus or minus the contract tolerance.
    Inputs:   trade - the trade.
    Output:   (lowest, highest) in MT, or None when the contract quantity is not known.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F02, S4-F09; default Q9 (tolerance in percent; no tolerance means exact)
    """
    # Unknown quantity: nothing to check against.
    if trade.quantity_mt is None:
        # Not known.
        return None
    # Tolerance percent as written, for example "+/- 2%".
    part = trade.quantity_mt * (first_number(trade.tolerance) or 0) / 100
    # Both ends.
    return trade.quantity_mt - part, trade.quantity_mt + part


def vessel_name(request: FinancingRequest) -> str:
    """Purpose:  The vessel of a request, for a message.
    Inputs:   request - the request with its nomination.
    Output:   the name, or "Vessel without a name".
    Errors:   none.
    Security: none.
    Scope:    BRD S4-F10
    """
    # As written.
    return request.nomination.vessel_name or "Vessel without a name"


def set_vessel_quantity(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command setVesselQuantity: the part of the contract that this vessel carries.
    Inputs:   trade; body {"qty" in MT, 0 for none, "request" with several vessels}; _user - unused.
    Output:   audit sentence.
    Errors:   InvalidTransition when locked, Step 4 is closed or the contract has one vessel; NotFound;
              ValidationFailed.
    Security: OWASP A01 role checked by the engine; A03 value checked; A04 - see split_reasons.
    Scope:    BRD S4-A02, S4-M04; default Q-S4-A02-1
    """
    # Open request and checked quantity.
    request, qty = open_request(trade, body), qty_of(body)
    # One vessel carries the whole contract.
    if qty and len(live_requests(trade)) == 1:
        # 409.
        refuse(
            "The contract has one vessel, so its bank split totals the contract quantity.", code="ONE_VESSEL"
        )
    # Zero takes the vessel quantity away.
    request.vessel_mt = qty or None
    # Save one column.
    request.save(update_fields=["vessel_mt", "updated_at"])
    # Removed.
    if not qty:
        # Audit sentence.
        return f"Removed the quantity of vessel {vessel_name(request)}"
    # Audit sentence.
    return f"Set the quantity of vessel {vessel_name(request)} to {mt(qty)} MT"


def whole_contract(trade: Trade, request: FinancingRequest) -> list[str]:
    """Purpose:  Check the split of the only vessel against the whole contract.
    Inputs:   trade - the trade; request - its request.
    Output:   reasons; empty when the total is inside the band.
    Errors:   none.
    Security: none.
    Scope:    BRD S4-W02, S4-A02, S4-A06; default Q9
    """
    # Allowed range and current total.
    limits, total = band(trade), allocated_total(request)
    # No quantity on the trade.
    if limits is None:
        # Plain reason.
        return [NO_QUANTITY]
    # Inside the band.
    if limits[0] <= total <= limits[1]:
        # Nothing to say.
        return []
    # Plain reason with the numbers.
    return [
        f"The bank split totals {mt(total)} MT. It must be between {mt(limits[0])} and {mt(limits[1])} MT."
    ]


def vessel_part(request: FinancingRequest) -> list[str]:
    """Purpose:  Check the split of one vessel against the quantity Treasury entered for it.
    Inputs:   request - the request.
    Output:   reasons; empty when the banks total the vessel's quantity.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # Nothing entered.
    if request.vessel_mt is None:
        # Plain reason.
        return [f"Enter the quantity that {vessel_name(request)} carries."]
    # Current total.
    total = allocated_total(request)
    # Equal.
    if total == request.vessel_mt:
        # Nothing to say.
        return []
    # Plain reason with the numbers.
    return [
        f"The bank split of {vessel_name(request)} totals {mt(total)} MT. "
        f"It must be {mt(request.vessel_mt)} MT."
    ]


def together(trade: Trade, requests: list[FinancingRequest]) -> list[str]:
    """Purpose:  Check that the vessels together stay within the contract quantity plus tolerance.
    Inputs:   trade - the trade; requests - its live requests.
    Output:   reasons; empty when they do.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1 (less is allowed: the rest may ship on a later vessel)
    """
    # Allowed range.
    limits = band(trade)
    # No quantity on the trade.
    if limits is None:
        # Plain reason.
        return [NO_QUANTITY]
    # All vessels.
    total = sum(request.vessel_mt or 0 for request in requests)
    # Within.
    if total <= limits[1]:
        # Nothing to say.
        return []
    # Plain reason with the numbers.
    return [f"The vessels together carry {mt(total)} MT. The contract allows up to {mt(limits[1])} MT."]


def split_reasons(trade: Trade, requests: list[FinancingRequest]) -> list[str]:
    """Purpose:  Say why the split cannot be approved, if it cannot.
    Inputs:   trade - the trade; requests - its live requests, at least one.
    Output:   reasons; empty when every total is right.
    Errors:   none.
    Security: OWASP A04 - with one vessel no part of the contract is left out without a word.
    Scope:    defaults Q9, Q-S4-A02-1
    """
    # One vessel for the whole contract, also when it had its own quantity beside another one.
    if len(requests) == 1:
        # Against the contract.
        return whole_contract(trade, requests[0])
    # Each vessel, then all together.
    return [reason for item in requests for reason in vessel_part(item)] + together(trade, requests)


def split_open(trade: Trade, requests: list[FinancingRequest]) -> list[str]:
    """Purpose:  Reasons the allocation cannot be submitted or approved yet.
    Inputs:   trade - the trade; requests - its live requests.
    Output:   reasons; empty when the split and the quotes are in order.
    Errors:   none.
    Security: OWASP A04 - the same check on submission and on approval.
    Scope:    BRD S4-W06, S4-A06; defaults Q9, Q-S4-A02-1, Q-S4-F03-1, Q-S4-F08-1
    """
    # Nothing to check.
    if not requests:
        # Plain reason.
        return ["There is no financing request for this trade."]
    # With several vessels each quote reason starts with the vessel.
    several = len(requests) > 1
    # Quote reasons of every request.
    quotes = [
        f"{vessel_name(item)}: {reason}" if several else reason
        for item in requests
        for reason in quote_reasons(item)
    ]
    # Split, then quotes.
    return split_reasons(trade, requests) + quotes
