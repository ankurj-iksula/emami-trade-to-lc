"""Module: reports / bank tranches of the consolidated MIS view.
One MisRow per bank tranche (Q-S6-A02-1): one per active bank line of the approved allocation with a
quantity above zero, merged with its LC when there is one; else one row with the financing and LC
columns empty. LC drafts that are on hold or cancelled never give a row or a value. An LC that
stands although its allocation was reopened (an issued one) keeps a row of its own.
Scope: BRD S6-D04, S6-F09 to S6-F15, S6-F17; defaults Q-S6-A02-1, Q13
"""

from apps.reports.facts import vessel_title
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
# LC statuses that come after submission, and after sending.
PACK_SUBMITTED, PACK_SENT = ("submitted", *PACK_APPROVED), ("sent", "issued")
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


def stamps_of(lc) -> dict:
    """Purpose:  The date stamps of one LC.
    Inputs:   lc - the LCApplication.
    Output:   the "_lc" stamps; those of a step the LC was taken back from are None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17; default Q-S6-F17-1 (a date stamp for each LC event)
    """
    # Stamp, its time, and the statuses in which it stands.
    events = (
        ("_lcSubmitted", lc.submitted_at, PACK_SUBMITTED),
        ("_lcApproved", lc.decided_at, PACK_APPROVED),
        ("_lcSent", lc.sent_at, PACK_SENT),
    )
    # Those that stand, and the issue date as typed.
    return {name: minutes(at) if lc.status in states else None for name, at, states in events} | {
        "_lcIssued": when(lc.issued_on)
    }


def lc_tranche(lc) -> dict:
    """Purpose:  The tranche values of one LC draft.
    Inputs:   lc - the LCApplication.
    Output:   tranche part of a MisRow, plus the "_lc" date stamps. An amount in another currency is
              left out, because the column is in US dollars.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F09 to S6-F15, S6-F17; default Q-S6-F17-1
    """
    # Tranche part.
    return {
        "bank": str(lc.bank_id),
        "allocatedMt": number(lc.quantity_mt),
        "fundingCode": lc.funding_code or None,
        "confPct": number(lc.confirmation_pct),
        "lcNo": lc.lc_number or None,
        "lcAmountUsd": number(lc.amount) if lc.currency == "USD" else None,
        "lcStatus": LC_STATUS[lc.status],
    } | stamps_of(lc)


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
    # Approved allocations: one for each vessel.
    requests = allocations(trade)
    # LC drafts that stand: not on hold, not cancelled.
    lcs = [lc for lc in trade.lc_applications.all() if lc.status in LC_STATUS]
    # They are approved together, so the last one gives the time.
    approved_at = getattr(next(reversed(requests), None), "approved_at", None)
    # One part per approved bank line, then the LCs with no line; else one empty part.
    return line_parts(requests, lcs) or [dict(EMPTY)], minutes(approved_at)


def lc_of(line, lcs: list, others: set):
    """Purpose:  Take the LC of a bank line out of the trade's standing LCs.
    Inputs:   line - the BankAllocation; lcs - the LCs not matched yet, the one found is removed;
              others - ids of the trade's other bank lines: each has its own LC, also for the same bank
              on another vessel.
    Output:   the LCApplication made from this line, else one of the same bank with no line, else None.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S6-A02-1, Q-S4-A02-1
    """
    # LCs of the same bank; one issued before a reopening is matched this way.
    same = [lc for lc in lcs if lc.bank_id == line.bank_id and lc.allocation_id not in others]
    # The one made from this line first.
    found = min(same, key=lambda lc: lc.allocation_id != line.pk, default=None)
    # Each LC is used once only.
    if found:
        # Taken.
        lcs.remove(found)
    # Its LC, if any.
    return found


def allocations(trade) -> list:
    """Purpose:  The approved financing requests (allocations) of a trade, one for each vessel.
    Inputs:   trade - the trade with financing requests prefetched.
    Output:   the FinancingRequests, first vessel first.
    Errors:   none.
    Security: only user-approved allocations count (Q-S6-M01-1).
    Scope:    BRD S4-A03; default Q-S4-A02-1
    """
    # Approved ones.
    approved = [item for item in trade.financing_requests.all() if item.status == "approved"]
    # In the order they were made.
    return sorted(approved, key=lambda item: item.pk)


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


def line_parts(requests: list, lcs: list) -> list[dict]:
    """Purpose:  Tranche parts of the allocations' bank lines, then of the LCs that have no line.
    Inputs:   requests - approved FinancingRequests; lcs - the trade's standing LCs.
    Output:   one part per active line with a quantity above zero, plus one per LC left over. With
              several vessels each part names its own vessel.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S6-A02-1, Q-S4-A02-1
    """
    # The lines of every vessel.
    lines = [line for request in requests for line in used_lines(request)]
    # Their ids.
    ids = {line.pk for line in lines}
    # A part for each.
    parts = [
        allocation_tranche(line, lc_of(line, lcs, ids - {line.pk})) | own_vessel(line, requests)
        for line in lines
    ]
    # Then the LCs that no line took.
    return parts + list(map(lc_tranche, lcs))


def own_vessel(line, requests: list) -> dict:
    """Purpose:  The vessel of a tranche when the contract ships on several.
    Inputs:   line - the bank line; requests - every approved request of the trade.
    Output:   {"vessel", "_vessels"} with its name, or {} with one vessel (the trade part has it).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F07; default Q-S4-A02-1
    """
    # The trade's own vessel is enough for one.
    if len(requests) == 1:
        # Nothing to add.
        return {}
    # The vessel of its request.
    name = next(vessel_title(item.nomination) for item in requests if item.pk == line.request_id)
    # Shown, and found by the vessel filter.
    return {"vessel": name or None, "_vessels": [name]}
