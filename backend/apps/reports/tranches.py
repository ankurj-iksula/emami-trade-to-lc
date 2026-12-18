"""Module: reports / bank tranches of the consolidated MIS view.
One MisRow per bank tranche (Q-S6-A02-1): one per active bank line of the approved allocation with a
quantity above zero, merged with its LC when there is one; else one row with the financing and LC
columns empty. LC drafts that are on hold or cancelled never give a row or a value. An LC that
stands although its allocation was reopened (an issued one) keeps a row of its own.
Scope: BRD S6-D04, S6-F09 to S6-F15, S6-F17; defaults Q-S6-A02-1, Q13
"""

from apps.reports.stamps import minutes
from apps.reports.values import related

# Screen LC status of each LC draft status (Q13). Drafts on hold or cancelled hold outdated values: no MIS.
LC_STATUS = {
    "draft": "Draft",
    "submitted": "Submitted for approval",
    "approved": "Approved",
    "sent": "Sent to bank",
    "issued": "Issued",
}
# LC draft states that mean the pack was approved.
PACK_APPROVED = ("approved", "sent", "issued")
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
    """Purpose:  A stored date as ISO text, or None.
    Inputs:   value - date or None.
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
        "lcStatus": LC_STATUS[lc.status],
        "_lcApproved": minutes(lc.decided_at) if lc.status in PACK_APPROVED else None,
        "_lcIssued": when(lc.issued_on),
    }


def allocation_tranche(line, lc) -> dict:
    """Purpose:  The tranche values of one bank line of an approved allocation, with its LC when there is one.
    Inputs:   line - the BankAllocation with its quote; lc - its standing LCApplication, or None.
    Output:   tranche part of a MisRow; the LC columns are empty without an LC.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F09 to S6-F15; default Q-S6-A02-1
    """
    # The bank's quote, if any.
    quote = related(line, "quote")
    # Values of the allocation.
    part = EMPTY | {
        "bank": str(line.bank_id),
        "allocatedMt": number(line.allocated_mt),
        "fundingCode": getattr(quote, "funding_code", "") or None,
        "confPct": number(getattr(quote, "confirmation_cost_pct", None)),
    }
    # The LC's own values win, except the allocated quantity; its empty ones hide nothing.
    own = {key: value for key, value in lc_tranche(lc).items() if value is not None} if lc else {}
    # Merged.
    return part | own | {"allocatedMt": part["allocatedMt"]}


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
    # LC drafts that stand: not on hold, not cancelled.
    lcs = [lc for lc in trade.lc_applications.all() if lc.status in LC_STATUS]
    # One part per approved bank line, then the LCs with no line; else one empty part.
    return line_parts(latest, lcs) or [dict(EMPTY)], minutes(getattr(latest, "approved_at", None))


def lc_of(line, lcs: list):
    """Purpose:  Take the LC of a bank line out of the trade's standing LCs.
    Inputs:   line - the BankAllocation; lcs - the LCs not matched yet; the one found is removed.
    Output:   the LCApplication made from this line, else one of the same bank, else None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A02-1
    """
    # LCs of the same bank; one issued before a reopening is matched this way.
    same = [lc for lc in lcs if lc.bank_id == line.bank_id]
    # The one made from this line first.
    found = min(same, key=lambda lc: lc.allocation_id != line.pk, default=None)
    # Each LC is used once only.
    if found:
        # Taken.
        lcs.remove(found)
    # Its LC, if any.
    return found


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


def used_lines(request) -> list:
    """Purpose:  The bank lines of an allocation that carry a quantity.
    Inputs:   request - approved FinancingRequest, or None.
    Output:   its active lines with a quantity above zero.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A02-1
    """
    # Lines of the allocation, if any.
    lines = request.allocations.all() if request else []
    # Active ones with a quantity.
    return [line for line in lines if line.active and line.allocated_mt > 0]


def line_parts(request, lcs: list) -> list[dict]:
    """Purpose:  Tranche parts of an allocation's bank lines, then of the LCs that have no line.
    Inputs:   request - approved FinancingRequest or None; lcs - the trade's standing LCs.
    Output:   one part per active line with a quantity above zero, plus one per LC left over.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A02-1
    """
    # Each line with its LC.
    parts = [allocation_tranche(line, lc_of(line, lcs)) for line in used_lines(request)]
    # LCs that stand without a line, such as an issued LC while the allocation is open again.
    return parts + [lc_tranche(lc) for lc in lcs]
