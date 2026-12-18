"""Module: reports / trade facts for the consolidated MIS view.
Reads the step tables once for a set of trades and gives the trade-level part of each MisRow: ids,
supplier, commodity, quantity and price, vessel, discharged quantity, stage and the date stamps
(steps 1 to 3, and when an LC of the trade was first submitted and first sent to the bank).
MIS reads only the system's own data and only records a user confirmed (Q-S6-M01-1).
Scope: BRD S6-A02, S6-F01 to S6-F08, S6-F16, S6-F17; defaults Q-S6-F05-1, Q-S6-F17-1, Q-S6-M02-1
"""

from collections import defaultdict

from django.db.models import Min, Q, Sum
from django.utils import timezone

from apps.core.models import AuditEntry
from apps.lc.models import LCApplication
from apps.mailbox.models import DocumentKind, InboundEmail
from apps.reports.values import as_float, blank_none, blank_text, related
from apps.trades.commodity_choice import master_ids
from apps.trades.models import ReviewStatus, Trade
from apps.vessels.models import VesselEvent, VesselNomination

# Screen stage of each trade stage (S6-F16; a completed trade stays in the LC stage).
STAGES = {
    "confirmation": "Trade confirmation",
    "contract": "Contract",
    "vessel": "Vessel",
    "financing": "Financing",
    "lc": "LC",
    "completed": "LC",
}
# Approval sentences the step engine writes, by date stamp (apps/trades/steps.py STEP_NAMES).
APPROVALS = {
    "tcConfirmed": "Approved trade confirmation",
    "contractConfirmed": "Approved sales contract",
    "vesselApproved": "Approved vessel and compliance",
}
# Trade-level LC stamps: the first LC draft submitted and the first pack sent to the bank.
LC_STAMPS = ("lcSubmitted", "lcSent")
# Nomination states that mean the vessel was approved.
VESSEL_OK = ("approved", "completed")
# Most trades one MIS view reads.
TRADE_LIMIT = 5000


def is_confirmed(record) -> bool:
    """Purpose:  Say whether a confirmation or contract record was confirmed by a user.
    Inputs:   record - TradeConfirmation, SalesContract or None.
    Output:   True when its status is confirmed.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M01-1
    """
    # Confirmed status only.
    return getattr(record, "status", "") == ReviewStatus.CONFIRMED


def confirmed_trades():
    """Purpose:  Trades with a user-confirmed TC or contract, newest first, with their joins.
    Inputs:   none.
    Output:   a queryset (at most 5000 trades) with LC drafts and allocations prefetched.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M01-1 (only records confirmed by a user are in MIS)
    """
    # Confirmed TC or confirmed contract.
    wanted = Q(confirmation__status=ReviewStatus.CONFIRMED) | Q(contract__status=ReviewStatus.CONFIRMED)
    # With supplier and step records.
    trades = Trade.objects.filter(wanted).select_related("supplier", "confirmation", "contract")
    # Later steps in a fixed number of extra queries.
    trades = trades.prefetch_related("lc_applications", "financing_requests__allocations__quote")
    # Newest first, capped.
    return trades.order_by("-pk")[:TRADE_LIMIT]


def approval_dates(trade_ids: list[int]) -> dict[str, dict[str, str]]:
    """Purpose:  The latest approval time of steps 1 to 3 per trade, from the audit trail.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id text: {stamp: ISO time}}.
    Errors:   none.
    Security: OWASP A09 - read only.
    Scope:    BRD S6-F17 (time stamps from the audit trail)
    """
    # Approval rows of these trades, oldest first so the latest wins.
    rows = AuditEntry.objects.filter(trade_ref__in=[str(pk) for pk in trade_ids], note__in=APPROVALS.values())
    # Stamp by sentence.
    stamp_of = {sentence: stamp for stamp, sentence in APPROVALS.items()}
    # Result.
    dates = defaultdict(dict)
    # Latest per stamp.
    for ref, note, at in rows.order_by("created_at").values_list("trade_ref", "note", "created_at"):
        # Overwrite with later ones.
        dates[ref][stamp_of[note]] = timezone.localtime(at).isoformat(timespec="minutes")
    # Plain dict.
    return dict(dates)


def minutes(moment) -> str | None:
    """Purpose:  A stored time as local ISO text to the minute, or None.
    Inputs:   moment - a datetime or None.
    Output:   "YYYY-MM-DDTHH:MM+05:30" in India time, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17
    """
    # Empty stays empty.
    return timezone.localtime(moment).isoformat(timespec="minutes") if moment else None


def lc_stamps(trade_ids: list[int]) -> dict[int, dict]:
    """Purpose:  When an LC draft of each trade was first submitted and first sent to the bank.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: {"lcSubmitted": ISO time or None, "lcSent": ISO time or None}}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17 (time stamps of the LC steps)
    """
    # Earliest times over every LC draft of each trade, in one query.
    rows = (
        LCApplication.objects.filter(trade_id__in=trade_ids)
        .values("trade_id")
        .annotate(submitted=Min("submitted_at"), sent=Min("sent_at"))
    )
    # Lookup.
    return {
        row["trade_id"]: {"lcSubmitted": minutes(row["submitted"]), "lcSent": minutes(row["sent"])}
        for row in rows
    }


def tc_received(trade_ids: list[int]) -> dict[int, str]:
    """Purpose:  When the first TC email of each trade was received.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: ISO time}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17 (date range filter uses the TC email date)
    """
    # Earliest TC email per trade.
    rows = (
        InboundEmail.objects.filter(trade_id__in=trade_ids, kind=DocumentKind.TRADE_CONFIRMATION)
        .values("trade_id")
        .annotate(first=Min("received_at"))
    )
    # Lookup.
    return {row["trade_id"]: timezone.localtime(row["first"]).isoformat(timespec="minutes") for row in rows}


def vessels_of(trade_ids: list[int]) -> dict[int, tuple]:
    """Purpose:  The approved vessel of each trade (the latest approved nomination) and its ETD.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: (vessel name, ETD date or None)}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F07
    """
    # Approved nominations, oldest first so the latest wins.
    rows = VesselNomination.objects.filter(trade_id__in=trade_ids, status__in=VESSEL_OK).order_by("pk")
    # Master name when matched, else the name as written.
    return {
        row.trade_id: (row.vessel.name if row.vessel_id else row.vessel_name, etd_of(row))
        for row in rows.select_related("vessel")
    }


def etd_of(nomination):
    """Purpose:  The departure date of a nomination: its ETD, else the first load date.
    Inputs:   nomination - the VesselNomination.
    Output:   a date or None.
    Errors:   none.
    Security: none.
    Scope:    default Q15 (on time against the contract shipment period)
    """
    # ETD, else the first load date when the model keeps one.
    moment = nomination.etd or getattr(nomination, "load_date", None)
    # Date part.
    return timezone.localdate(moment) if hasattr(moment, "date") else moment


def discharged_of(trade_ids: list[int]) -> dict[int, float]:
    """Purpose:  The discharged quantity of each trade: the sum of its discharge events.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: MT}; trades with no discharge event are left out (null on screen).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F08; default Q-S6-F08-1 (never split by the system)
    """
    # Sum per trade.
    rows = (
        VesselEvent.objects.filter(
            nomination__trade_id__in=trade_ids, kind="discharge", quantity_mt__isnull=False
        )
        .values("nomination__trade_id")
        .annotate(total=Sum("quantity_mt"))
    )
    # Lookup.
    return {row["nomination__trade_id"]: float(row["total"]) for row in rows}


def trade_part(trade: Trade, lookups: dict) -> dict:
    """Purpose:  The trade-level values of a MisRow.
    Inputs:   trade - the trade with joins; lookups - results of the batch readers above.
    Output:   the trade part of the row, with the "_" keys kept for filters and stats.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F01 to S6-F08, S6-F16; defaults Q-S6-F05-1, Q-S6-M02-1
    """
    # Approved vessel and its departure date.
    vessel, departure = lookups["vessels"].get(trade.pk, (None, None))
    # Row part.
    return {
        "tradeId": str(trade.pk),
        "tcNo": trade.tc_reference,
        "contractNo": blank_none(trade.contract_reference),
        "supplier": supplier_of(trade),
        "supplierInMaster": trade.supplier_id is not None,
        "commodity": trade.commodity,
        "qtyMt": as_float(trade.quantity_mt),
        "priceUsd": as_float(trade.price_per_mt),
        "fromTc": not is_confirmed(related(trade, "contract")),
        "vessel": vessel,
        "dischargedMt": lookups["discharged"].get(trade.pk),
        "stage": STAGES.get(trade.stage, "Trade confirmation"),
        "dates": dates_of(trade.pk, lookups),
        "_supplierId": blank_text(trade.supplier_id),
        "_commodityId": blank_text(
            trade.commodity_master_id or lookups["commodities"].get(trade.commodity.strip().lower())
        ),
        "_onTime": on_time(departure, trade.shipment_to),
    }


def dates_of(trade_id: int, lookups: dict) -> dict:
    """Purpose:  The trade-level date stamps of a MisRow (steps 1 to 3, and the first LC submitted and sent).
    Inputs:   trade_id - trade id; lookups - batch results.
    Output:   {"tcReceived", "tcConfirmed", "contractConfirmed", "vesselApproved", "lcSubmitted",
              "lcSent"}; missing ones are None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17
    """
    # Approval stamps of this trade.
    stamps = lookups["approvals"].get(str(trade_id), {})
    # LC stamps of this trade.
    lc = lookups["lc"].get(trade_id, {})
    # Received date first, then the approvals, then the LC stamps.
    return (
        {"tcReceived": lookups["received"].get(trade_id)}
        | {key: stamps.get(key) for key in APPROVALS}
        | {key: lc.get(key) for key in LC_STAMPS}
    )


def supplier_of(trade: Trade) -> str:
    """Purpose:  The supplier of a trade as named in the master, else as written on the TC.
    Inputs:   trade - the trade with its supplier joined.
    Output:   the name.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F03; default Q-S6-M02-1
    """
    # Master name, else the name as read.
    return trade.supplier.name if trade.supplier_id else trade.seller_name


def on_time(departure, last_day) -> bool | None:
    """Purpose:  Say whether a trade shipped on time.
    Inputs:   departure - ETD or first load date; last_day - last day of the contract shipment period.
    Output:   True on or before the last day, False after it, None when either date is missing.
    Errors:   none.
    Security: none.
    Scope:    default Q15
    """
    # Unknown without both dates.
    if departure is None or last_day is None:
        # Unknown.
        return None
    # On or before the last day.
    return departure <= last_day


def trade_parts(trades) -> list[tuple[Trade, dict]]:
    """Purpose:  The trade-level MIS values of many trades, in a fixed number of queries.
    Inputs:   trades - trades with joins.
    Output:   list of (trade, trade part).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A02
    """
    # Trades as a list.
    trades = list(trades)
    # Ids.
    ids = [trade.pk for trade in trades]
    # Batch lookups.
    lookups = {
        "approvals": approval_dates(ids),
        "received": tc_received(ids),
        "vessels": vessels_of(ids),
        "discharged": discharged_of(ids),
        "lc": lc_stamps(ids),
        "commodities": master_ids(),
    }
    # Parts.
    return [(trade, trade_part(trade, lookups)) for trade in trades]
