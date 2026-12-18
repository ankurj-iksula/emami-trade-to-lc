"""Module: reports / MIS statistics and measures.
Supplier-wise statistics, bank-wise LC distribution and the five lifecycle measures, worked out from
the consolidated rows. Only LCs with status Approved, Given to bank or Issued are counted
(Q-S6-A03-1); confirmation cost is a simple average across the counted LCs (Q-S6-A03-2).
Scope: BRD S6-A03, S6-A04, S6-A05, S6-W05, S6-D02, S6-D03; defaults Q15, Q-S6-W05-1
"""

from collections import defaultdict
from datetime import datetime

from apps.mailbox.models import DocumentKind, InboundEmail
from apps.masters.models import Bank
from apps.reports.edited import edited_share
from apps.trades.models import ReconciliationLine, ReviewStatus, SalesContract

# LC statuses that are counted.
COUNTED = ("Approved", "Given to bank", "Issued")
# Seconds in an hour and in a day.
HOUR, DAY = 3600, 86400
# What the unlinked emails measure covers, for the screen and the Excel file.
UNLINKED_SCOPE = "all emails, not only the filtered trades"


def average(values) -> float | None:
    """Purpose:  The simple average of the values that exist, rounded to 4 places.
    Inputs:   values - numbers or None.
    Output:   the average, or None when no value exists.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A03-2
    """
    # Values that exist.
    found = [value for value in values if value is not None]
    # Average or None.
    return round(sum(found) / len(found), 4) if found else None


def per_trade(rows: list[dict]) -> list[dict]:
    """Purpose:  One row per trade (the first tranche), for trade-level sums.
    Inputs:   rows - consolidated rows.
    Output:   rows with distinct trade ids.
    Errors:   none.
    Security: none.
    Scope:    MIS (trade values repeat on each tranche row)
    """
    # First row per trade id, in order.
    return list({row["tradeId"]: row for row in reversed(rows)}.values())[::-1]


def supplier_stat(rows: list[dict], finance: bool) -> dict:
    """Purpose:  The statistics of one supplier.
    Inputs:   rows - its consolidated rows, at least one; finance - may see costs.
    Output:   the SupplierStat dict; supplierId is None for a seller that is not in the master.
    Errors:   none.
    Security: Q-S6-A06-1 - the average cost is null for users without the financing view right.
    Scope:    BRD S6-A03
    """
    # Counted LCs.
    lcs = counted(rows)
    # One row per trade for discharge and timing.
    trades = per_trade(rows)
    # Stat shape.
    return {
        "supplier": rows[0]["supplier"],
        "supplierId": rows[0]["_supplierId"] or None,
        "supplierInMaster": rows[0]["supplierInMaster"],
        "lcCount": len(lcs),
        "totalUsd": total(lcs, "lcAmountUsd"),
        "avgConfPct": average_cost(lcs, finance),
        "dischargedMt": total(trades, "dischargedMt"),
        "onTime": timed(trades, True),
        "delayed": timed(trades, False),
    }


def counted(rows: list[dict]) -> list[dict]:
    """Purpose:  The rows whose LC is counted (Approved, Given to bank, Issued).
    Inputs:   rows - consolidated rows.
    Output:   the counted rows.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-A03-1
    """
    # Counted statuses only.
    return [row for row in rows if row["lcStatus"] in COUNTED]


def total(rows: list[dict], key: str) -> float:
    """Purpose:  Sum one numeric key over rows; empty values count as zero.
    Inputs:   rows - rows; key - numeric key.
    Output:   the sum.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A03, S6-A04
    """
    # Sum.
    return sum(row[key] or 0 for row in rows)


def average_cost(rows: list[dict], finance: bool) -> float | None:
    """Purpose:  Simple average confirmation cost of the rows, for financing viewers only.
    Inputs:   rows - counted rows; finance - may see costs.
    Output:   the average, or None.
    Errors:   none.
    Security: Q-S6-A06-1.
    Scope:    default Q-S6-A03-2
    """
    # Hidden without the right.
    return average(row["confPct"] for row in rows) if finance else None


def timed(trades: list[dict], on_time: bool) -> int:
    """Purpose:  Count trades shipped on time, or delayed.
    Inputs:   trades - one row per trade; on_time - True to count on time, False to count delayed.
    Output:   the count; trades with unknown dates are in neither count.
    Errors:   none.
    Security: none.
    Scope:    default Q15
    """
    # Exact flag only.
    return sum(1 for row in trades if row["_onTime"] is on_time)


def group_by(rows: list[dict], key: str) -> dict[str, list[dict]]:
    """Purpose:  Group rows by one key.
    Inputs:   rows - consolidated rows; key - row key.
    Output:   {value: rows}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A03, S6-A04
    """
    # Groups in first-seen order.
    groups = defaultdict(list)
    # Each row.
    for row in rows:
        # Into its group.
        groups[row[key]].append(row)
    # Plain dict.
    return dict(groups)


def supplier_stats(rows: list[dict], finance: bool) -> list[dict]:
    """Purpose:  Statistics of every supplier in the rows, by name.
    Inputs:   rows - consolidated rows; finance - may see costs.
    Output:   list of SupplierStat dicts, sorted by supplier.
    Errors:   none.
    Security: see supplier_stat.
    Scope:    BRD S6-A03, S6-D02; default Q-S6-M02-1 (a seller not in the master keeps its own line)
    """
    # One group per master record, and one per name that is not in the master.
    keyed = [row | {"_key": row["_supplierId"] or f"name:{row['supplier']}"} for row in rows]
    # One stat per supplier.
    stats = [supplier_stat(group, finance) for group in group_by(keyed, "_key").values()]
    # By name.
    return sorted(stats, key=lambda stat: stat["supplier"])


def bank_stats(rows: list[dict], finance: bool) -> list[dict]:
    """Purpose:  LC count, value and average confirmation cost of every bank in the bank master.
    Inputs:   rows - consolidated rows; finance - may see costs.
    Output:   list of BankStat dicts; banks with no counted LC show zero.
    Errors:   none.
    Security: Q-S6-A06-1 - the average cost is null for users without the financing view right.
    Scope:    BRD S6-A04, S6-D03
    """
    # Counted LCs by bank.
    groups = group_by(counted(rows), "bank")
    # One stat per master bank.
    return [
        bank_stat(str(pk), groups.get(str(pk), []), finance)
        for pk in Bank.objects.order_by("name").values_list("pk", flat=True)
    ]


def bank_stat(bank_id: str, lcs: list[dict], finance: bool) -> dict:
    """Purpose:  The statistics of one bank.
    Inputs:   bank_id - bank id text; lcs - its counted rows; finance - may see costs.
    Output:   the BankStat dict.
    Errors:   none.
    Security: Q-S6-A06-1.
    Scope:    BRD S6-A04
    """
    # Stat shape.
    return {
        "bank": bank_id,
        "lcCount": len(lcs),
        "lcValueUsd": total(lcs, "lcAmountUsd"),
        "avgConfPct": average_cost(lcs, finance),
    }


def gap(start, end, unit: int) -> float | None:
    """Purpose:  Time between two ISO stamps in hours or days.
    Inputs:   start, end - ISO text or None; unit - seconds per unit.
    Output:   the gap, or None when either stamp is missing.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # Unknown without both.
    if not (start and end):
        # Unknown.
        return None
    # Difference in units (date-only stamps count from midnight).
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / unit


def measures(rows: list[dict]) -> dict:
    """Purpose:  The five lifecycle measures of the rows shown (no targets).
    Inputs:   rows - consolidated rows.
    Output:   the MisMeasures dict; a measure with no data is null. unlinkedEmails covers every email,
              whatever the filters; unlinkedEmailsScope says so.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05; default Q-S6-W05-1
    """
    # One row per trade.
    trades = per_trade(rows)
    # Trade ids.
    ids = [row["tradeId"] for row in trades]
    # Contracts a user confirmed.
    contracts = SalesContract.objects.filter(trade_id__in=ids, status=ReviewStatus.CONFIRMED)
    # Differences per trade (TC) and per tranche (LC).
    tc_hours = average(gap(r["dates"]["tcReceived"], r["dates"]["tcConfirmed"], HOUR) for r in trades)
    # Vessel approval to LC pack approval.
    lc_days = average(gap(r["dates"]["vesselApproved"], r["dates"]["lcPackApproved"], DAY) for r in rows)
    # Their number, and their variance lines.
    confirmed = contracts.count()
    # Lines of those contracts only.
    variances = ReconciliationLine.objects.filter(contract__in=contracts, outcome="variance").count()
    # Measures.
    return {
        "tcToConfirmedHours": rounded(tc_hours, 1),
        "vesselToLcApprovedDays": rounded(lc_days, 1),
        "editedSharePct": edited_share(ids),
        "variancesPerTrade": rounded(variances / confirmed, 2) if confirmed else None,
        "unlinkedEmails": unlinked_emails(),
        "unlinkedEmailsScope": UNLINKED_SCOPE,
    }


def rounded(value: float | None, places: int) -> float | None:
    """Purpose:  Round a measure, keeping None.
    Inputs:   value - number or None; places - decimal places.
    Output:   the rounded number or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # Empty stays empty.
    return None if value is None else round(value, places)


def unlinked_emails() -> int:
    """Purpose:  Count the emails that are not linked to a trade, in the whole mailbox.
    Inputs:   none.
    Output:   emails of every type with no trade, except those a user marked not relevant.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05 (unlinked emails); default Q-S6-W05-1
    """
    # Type "other" counts too.
    return (
        InboundEmail.objects.filter(trade=None, not_relevant=False).exclude(kind=DocumentKind.LC_PLAN).count()
    )
