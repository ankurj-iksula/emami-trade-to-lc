"""Module: reports / LC lines of the consolidated MIS view.
One MisRow per LC line that finance released, that the bank has, or that needs no LC (CAD); else one row
with the financing and LC columns empty. Cancelled drafts never give a row or a value.
Scope: BRD S6-D04, S6-F09 to S6-F15, S6-F17; defaults Q-S6-A02-1, Q-S6-M01-1, Q13; decision D34
"""

from apps.core.values import ident
from apps.financing.parts import percent_of
from apps.plan.lines import is_cad, is_locked, vessel_of
from apps.reports.facts import vessel_title
from apps.reports.stamps import minutes
from apps.reports.values import related

# Screen LC status of each LC draft status (Q13). Cancelled drafts hold outdated values: no MIS.
LC_STATUS = {
    "draft": "Draft",
    "submitted": "Submitted for approval",
    "approved": "Approved",
    "given": "Given to bank",
    "issued": "Issued",
}
# LC draft states that mean the pack was approved.
PACK_APPROVED = ("approved", "given", "issued")
# Keys of a line with no value yet.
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


def lc_stamps(lc) -> dict:
    """Purpose:  The dates of an LC.
    Inputs:   lc - the LC.
    Output:   submitted, approved and issued; None while that state is not reached.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-F17-1
    """
    # Past the approval.
    approved = lc.status in PACK_APPROVED
    # A returned draft has no submitted date.
    submitted = approved or lc.status == "submitted"
    # By key.
    return {
        "_lcSubmitted": minutes(lc.submitted_at) if submitted else None,
        "_lcApproved": minutes(lc.decided_at) if approved else None,
        "_lcIssued": when(lc.issued_on),
    }


def lc_part(lc) -> dict:
    """Purpose:  The LC values and date stamps of a line.
    Inputs:   lc - its LCApplication, or None for CAD.
    Output:   part of a MisRow, plus the "_lc" stamps; a stamp of a step the LC was taken back from is
              None. An amount in another currency is left out, because the column is in US dollars.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F11 to S6-F15, S6-F17; default Q-S6-F17-1
    """
    # No LC yet.
    if lc is None:
        # Nothing to add.
        return {}
    # Number, amount and status.
    return lc_stamps(lc) | {
        "lcNo": lc.lc_number or None,
        "lcAmountUsd": number(lc.amount) if lc.currency == "USD" else None,
        "lcStatus": LC_STATUS[lc.status],
    }


def line_tranche(line) -> dict:
    """Purpose:  The MIS values of one LC line.
    Inputs:   line - an LCLine with its quote and LC application.
    Output:   part of a MisRow with its date stamps and vessel.
    Errors:   none.
    Security: funding code and cost are removed later for users without the financing right.
    Scope:    BRD S6-F08 to S6-F15, S6-F17; decision D34
    """
    # Quote and vessel, if any.
    quote, vessel = related(line, "quote"), vessel_of(line)
    # Rate of the confirmation part.
    rate = quote.parts.get("conf", {}).get("rate", "") if quote else ""
    # Values of the line and its quote.
    part = {
        "bank": ident(line.bank_id),
        "allocatedMt": number(line.quantity_mt),
        "fundingCode": getattr(quote, "funding_code", "") or None,
        "confPct": number(percent_of(rate)),
        "_goAhead": minutes(quote.go_ahead_at) if quote else None,
        "_lcGiven": when(line.given_on),
        "_vessel": vessel_title(vessel) if vessel else line.vessel_text,
    }
    # With its LC.
    return EMPTY | part | lc_part(related(line, "lc_application"))


def is_decided(line) -> bool:
    """Purpose:  Say whether a line counts in the MIS.
    Inputs:   line - the line.
    Output:   True with the go-ahead of finance, at the bank, or for CAD.
    Errors:   none.
    Security: an allocation nobody released is never shown as a fact (Q-S6-M01-1).
    Scope:    default Q-S6-M01-1; decision D34
    """
    # Go-ahead of finance.
    released = getattr(related(line, "quote"), "go_ahead_at", None)
    # Any of the three.
    return bool(released) or is_locked(line) or is_cad(line)


def name_vessels(parts: list[dict]) -> list[dict]:
    """Purpose:  Give each row its own vessel when the trade ships on several.
    Inputs:   parts - the rows of one trade.
    Output:   the same rows; with one vessel the row keeps the vessel of the trade.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # Vessels of the lines.
    several = len({part["_vessel"] for part in parts}) > 1
    # Row by row.
    for part in parts:
        # The name is only used here.
        name = part.pop("_vessel")
        # Shown and found by the vessel filter.
        part.update({"vessel": name or None, "_vessels": [name]} if several else {})
    # The rows.
    return parts


def tranches_of(trade) -> list[dict]:
    """Purpose:  The line parts of one trade.
    Inputs:   trade - the trade with its lines prefetched (facts.confirmed_trades).
    Output:   one dict per decided line, at least one.
    Errors:   none.
    Security: see is_decided.
    Scope:    default Q-S6-A02-1
    """
    # Oldest line first.
    lines = sorted(trade.lc_lines.all(), key=lambda line: line.pk)
    # Those that count.
    parts = [line_tranche(line) for line in lines if not line.removed and is_decided(line)]
    # A trade without lines still has its row.
    return name_vessels(parts) or [dict(EMPTY)]
