"""Module: reports / bank tranches of the consolidated MIS view.
One MisRow per bank tranche (Q-S6-A02-1): one per LC draft when LC drafts exist, else one per bank
line of the approved allocation, else one row with the financing and LC columns empty.
Scope: BRD S6-D04, S6-F09 to S6-F15, S6-F17; defaults Q-S6-A02-1, Q13
"""

from apps.reports.values import related

# Screen LC status of each LC draft status (Q13). A draft on hold is a draft.
LC_STATUS = {
    "draft": "Draft",
    "onHold": "Draft",
    "submitted": "Submitted for approval",
    "approved": "Approved",
    "sent": "Sent to bank",
    "issued": "Issued",
}
# LC draft states that mean the pack was approved.
PACK_APPROVED = ("approved", "sent", "issued")
# Draft states left out of MIS (kept in the system, never counted).
LEFT_OUT = ("cancelled",)
# Tranche keys with no value yet.
EMPTY = dict.fromkeys(("bank", "allocatedMt", "fundingCode", "confPct", "lcNo", "lcAmountUsd", "lcStatus"))


def number(value) -> float | None:
    """Purpose:  A stored decimal as a float, or None.
    Inputs:   value - Decimal or None.
    Output:   float or None.
    Errors:   none.
    Security: none.
    Scope:    MIS
    """
    # Empty stays empty.
    return None if value is None else float(value)


def when(value) -> str | None:
    """Purpose:  A stored date or time as ISO text, or None.
    Inputs:   value - date, datetime or None.
    Output:   ISO text or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17
    """
    # Empty stays empty.
    return None if value is None else value.isoformat()


def lc_tranche(lc) -> dict:
    """Purpose:  The tranche values of one LC draft.
    Inputs:   lc - the LCApplication.
    Output:   tranche part of a MisRow, plus "_lcApproved" and "_lcIssued" date stamps.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F09 to S6-F15
    """
    # Tranche part.
    return {
        "bank": str(lc.bank_id),
        "allocatedMt": number(lc.quantity_mt),
        "fundingCode": lc.funding_code or None,
        "confPct": number(lc.confirmation_pct),
        "lcNo": lc.lc_number or None,
        "lcAmountUsd": number(lc.amount),
        "lcStatus": LC_STATUS.get(lc.status),
        "_lcApproved": when(lc.decided_at) if lc.status in PACK_APPROVED else None,
        "_lcIssued": when(lc.issued_on),
    }


def allocation_tranche(line) -> dict:
    """Purpose:  The tranche values of one bank line of an approved allocation (no LC draft yet).
    Inputs:   line - the BankAllocation with its quote.
    Output:   tranche part of a MisRow; the LC columns are empty.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F09 to S6-F12 (funding code and cost from the approved quote)
    """
    # The bank's quote, if any.
    quote = related(line, "quote")
    # Tranche part.
    return EMPTY | {
        "bank": str(line.bank_id),
        "allocatedMt": number(line.allocated_mt),
        "fundingCode": getattr(quote, "funding_code", "") or None,
        "confPct": number(getattr(quote, "confirmation_cost_pct", None)),
    }


def tranches_of(trade) -> tuple[list[dict], str | None]:
    """Purpose:  The tranche parts of one trade and its allocation approval time.
    Inputs:   trade - the trade with LC drafts and financing requests prefetched.
    Output:   (tranche parts, allocation approved ISO time or None).
    Errors:   none.
    Security: only user-approved allocations are shown (Q-S6-M01-1).
    Scope:    default Q-S6-A02-1
    """
    # Latest approved allocation, if any.
    latest = latest_allocation(trade)
    # LC drafts that count in MIS.
    lcs = [lc_tranche(lc) for lc in trade.lc_applications.all() if lc.status not in LEFT_OUT]
    # One part per LC, else per approved bank line, else one empty part.
    return lcs or line_parts(latest) or [dict(EMPTY)], when(getattr(latest, "approved_at", None))


def latest_allocation(trade):
    """Purpose:  The latest approved financing request (allocation) of a trade.
    Inputs:   trade - the trade with financing requests prefetched.
    Output:   the FinancingRequest, or None.
    Errors:   none.
    Security: only user-approved allocations count (Q-S6-M01-1).
    Scope:    BRD S4-A03
    """
    # Approved ones.
    approved = [item for item in trade.financing_requests.all() if item.status == "approved"]
    # Newest.
    return max(approved, key=lambda item: item.pk, default=None)


def line_parts(request) -> list[dict]:
    """Purpose:  Tranche parts of the active bank lines of an allocation.
    Inputs:   request - FinancingRequest or None.
    Output:   one part per active bank line; empty without an allocation.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A02-1
    """
    # Lines of the allocation, if any.
    lines = request.allocations.all() if request else []
    # Active ones.
    return [allocation_tranche(line) for line in lines if line.active]
