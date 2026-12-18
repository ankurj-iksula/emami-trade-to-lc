"""Module: reports / trade facts for the consolidated MIS view.
Reads the step tables once for a set of trades and gives the trade-level part of each MisRow: ids,
supplier, commodity, quantity and price, vessel, discharged quantity, stage and the date stamps of
stamps.py. While the contract is not confirmed, quantity and price are those of the confirmed TC.
MIS reads only the system's own data and only records a user confirmed (Q-S6-M01-1).
Scope: BRD S6-A02, S6-F01 to S6-F08, S6-F16, S6-F17; defaults Q-S6-F04-1, Q-S6-F05-1, Q-S6-F17-1,
       Q-S6-M01-1, Q-S6-M02-1
"""

from django.db.models import Min, Q, Sum
from django.utils import timezone

from apps.extraction.models import ExtractedField
from apps.masters.models import Commodity
from apps.reports.stamps import approval_dates, dates_of, tc_received
from apps.reports.values import as_float, blank_none, blank_text, related
from apps.trades.commodity_choice import master_ids
from apps.trades.currency import currency_in
from apps.trades.models import ReviewStatus, Trade, TradeConfirmation
from apps.trades.values import first_number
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


def user_confirmed():
    """Purpose:  Every trade whose TC or contract a user confirmed: the one scope of MIS and the reports.
    Inputs:   none.
    Output:   a queryset of trades.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M01-1 (only records confirmed by a user are in MIS)
    """
    # Confirmed TC or confirmed contract.
    wanted = Q(confirmation__status=ReviewStatus.CONFIRMED) | Q(contract__status=ReviewStatus.CONFIRMED)
    # Those trades.
    return Trade.objects.filter(wanted)


def confirmed_trades():
    """Purpose:  The trades of user_confirmed, newest first, with their joins.
    Inputs:   none.
    Output:   a queryset (at most 5000 trades) with LC lines, quotes and LC drafts prefetched.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-M01-1
    """
    # With supplier and step records.
    trades = user_confirmed().select_related("supplier", "confirmation", "contract")
    # Later steps in a fixed number of extra queries.
    trades = trades.prefetch_related(
        "nominations",
        "lc_lines__quote",
        "lc_lines__lc_application",
        "lc_lines__bank",
        "lc_lines__nomination__vessel",
    )
    # Newest first, capped.
    return trades.order_by("-pk")[:TRADE_LIMIT]


def vessels_of(trade_ids: list[int]) -> dict[int, list[tuple]]:
    """Purpose:  The approved vessels of each trade and their departure dates.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: [(vessel name, ETD date or None)]}, in the order of the nominations; a ship
              that makes two voyages for the contract is there twice.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F07; default Q-S4-A02-1 (a contract may ship on several vessels)
    """
    # Approved nominations, oldest first, with their first loading date.
    rows = (
        VesselNomination.objects.filter(trade_id__in=trade_ids, status__in=VESSEL_OK)
        .annotate(first_load=Min("events__event_at", filter=Q(events__kind=VesselEvent.Kind.LOADING)))
        .order_by("pk")
    )
    # An empty entry per trade.
    found = {pk: [] for pk in trade_ids}
    # Each vessel.
    for row in rows.select_related("vessel"):
        # By its name.
        found[row.trade_id].append((vessel_title(row), etd_of(row)))
    # Lookup.
    return found


def vessel_title(nomination) -> str:
    """Purpose:  The name of a nominated vessel in the MIS.
    Inputs:   nomination - the VesselNomination with its master record joined.
    Output:   the name in the Vessel Master when matched, else the name as written.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F07
    """
    # The master's spelling wins.
    return nomination.vessel.name if nomination.vessel_id else nomination.vessel_name


def etd_of(nomination):
    """Purpose:  The departure date of a nomination: its ETD, else the date of its first loading event.
    Inputs:   nomination - the VesselNomination, with "first_load" annotated.
    Output:   a date in India time, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q15 (on time against the contract shipment period)
    """
    # ETD, else the first loading event.
    moment = nomination.etd or nomination.first_load
    # Date part.
    return timezone.localdate(moment) if moment else None


def discharged_of(trade_ids: list[int]) -> dict[int, float]:
    """Purpose:  The discharged quantity of each trade: the sum over its approved vessels' discharge events.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: MT}; trades with no discharge event are left out (null on screen).
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F08; default Q-S6-F08-1 (never split by the system)
    """
    # Sum per trade.
    rows = (
        VesselEvent.objects.filter(
            nomination__trade_id__in=trade_ids,
            nomination__status__in=VESSEL_OK,
            kind="discharge",
            quantity_mt__isnull=False,
        )
        .values("nomination__trade_id")
        .annotate(total=Sum("quantity_mt"))
    )
    # Lookup.
    return {row["nomination__trade_id"]: float(row["total"]) for row in rows}


def tc_terms(trade_ids: list[int]) -> dict[int, dict[str, str]]:
    """Purpose:  The quantity and price of every confirmed TC, as the user checked them.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: {"quantity": text, "price": text}}; trades with no confirmed TC are left out.
    Errors:   none.
    Security: only a TC a user confirmed counts (Q-S6-M01-1).
    Scope:    default Q-S6-F05-1
    """
    # Confirmed TCs that were read from a document.
    records = TradeConfirmation.objects.filter(
        trade_id__in=trade_ids, status=ReviewStatus.CONFIRMED, extraction__isnull=False
    )
    # Their readings and trades.
    owners = dict(records.values_list("extraction_id", "trade_id"))
    # An empty entry per trade, so a value the TC does not give stays empty.
    terms = {pk: {} for pk in owners.values()}
    # Their two fields in one query; rejected lines are left out.
    fields = ExtractedField.objects.filter(extraction_id__in=owners, key__in=("quantity", "price"))
    # Each field.
    for item in fields.exclude(review=ExtractedField.Review.REJECTED):
        # The edited value wins.
        terms[owners[item.extraction_id]][item.key] = item.final_value
    # Lookup.
    return terms


def dollars(trade: Trade, terms: dict | None, price) -> float | None:
    """Purpose:  The price of a trade for the US dollar column.
    Inputs:   trade - the trade; terms - the confirmed TC's texts while the TC is the source, else None;
              price - the price per MT.
    Output:   the price, or None when the trade or the price text names another currency.
    Errors:   none.
    Security: OWASP A04 - a price in another currency is never shown as US dollars.
    Scope:    BRD S6-F06
    """
    # Both the stored currency and the words of the TC.
    named = {trade.currency, currency_in((terms or {}).get("price", ""))}
    # Only US dollars, or a TC that names no currency.
    return as_float(price) if named <= {"USD", None} else None


def amounts_of(trade: Trade, lookups: dict) -> dict:
    """Purpose:  Quantity and price of a MisRow, and where they come from.
    Inputs:   trade - the trade with joins; lookups - batch results.
    Output:   {"qtyMt", "priceUsd", "fromTc"}; fromTc is True until the contract is confirmed, and
              priceUsd is None for a price in another currency.
    Errors:   none.
    Security: see dollars.
    Scope:    BRD S6-F05, S6-F06; default Q-S6-F05-1
    """
    # Contract confirmed by a user.
    from_tc = not is_confirmed(related(trade, "contract"))
    # The confirmed TC, while it is the source.
    terms = lookups["tc"].get(trade.pk) if from_tc else None
    # Contract confirmed, or a TC with no reading: the trade's own columns.
    if terms is None:
        # Stored values.
        quantity, price = trade.quantity_mt, trade.price_per_mt
    else:
        # As read and checked, never the values of a contract that was reopened.
        quantity, price = (first_number(terms.get(key) or "") for key in ("quantity", "price"))
    # Row part.
    return {"qtyMt": as_float(quantity), "priceUsd": dollars(trade, terms, price), "fromTc": from_tc}


def commodity_of(trade: Trade, lookups: dict) -> dict:
    """Purpose:  The commodity of a MisRow: as written, and its record in the Commodity Master.
    Inputs:   trade - the trade; lookups - batch results.
    Output:   {"commodity" as written, "commodityMaster" master name or None, "_commodityId"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F04; default Q-S6-F04-1
    """
    # The user's choice, else a record with exactly the same name.
    found = trade.commodity_master_id or lookups["commodityIds"].get(trade.commodity.strip().lower())
    # Row part.
    return {
        "commodity": trade.commodity,
        "commodityMaster": lookups["commodityNames"].get(found),
        "_commodityId": blank_text(found),
    }


def approved_steps(trade: Trade, vessels: list) -> dict[str, bool]:
    """Purpose:  Say which of steps 1 to 3 are approved now.
    Inputs:   trade - the trade with joins; vessels - its approved vessels, see vessels_of.
    Output:   {date stamp: True while that step is approved}.
    Errors:   none.
    Security: none.
    Scope:    default Q-S6-F17-1
    """
    # One flag per approval stamp.
    return {
        "tcConfirmed": is_confirmed(related(trade, "confirmation")),
        "contractConfirmed": is_confirmed(related(trade, "contract")),
        "vesselApproved": bool(vessels),
    }


def trade_part(trade: Trade, lookups: dict) -> dict:
    """Purpose:  The trade-level values of a MisRow.
    Inputs:   trade - the trade with joins; lookups - results of the batch readers above.
    Output:   the trade part of the row, with the "_" keys kept for filters and stats.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F01..S6-F08, S6-F16; defaults Q-S6-F05-1, Q-S6-M02-1
    """
    # Approved vessels with their departure dates.
    vessels = lookups["vessels"].get(trade.pk, [])
    # Their names, each once.
    names = list(dict.fromkeys(name for name, _etd in vessels))
    # Steps approved now.
    approved = approved_steps(trade, vessels)
    # Row part, with the commodity and the amounts.
    return {
        "tradeId": str(trade.pk),
        "tcNo": trade.tc_reference,
        "contractNo": blank_none(trade.contract_reference) if approved["contractConfirmed"] else None,
        "supplier": supplier_of(trade),
        "supplierInMaster": trade.supplier_id is not None,
        **commodity_of(trade, lookups),
        **amounts_of(trade, lookups),
        "vessel": " and ".join(names) or None,
        "dischargedMt": lookups["discharged"].get(trade.pk),
        "stage": STAGES.get(trade.stage, "Trade confirmation"),
        "dates": dates_of(trade.pk, lookups, approved),
        "_supplierId": blank_text(trade.supplier_id),
        "_vessels": names,
        "_onTime": on_time([etd for _name, etd in vessels], trade.shipment_to),
    }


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


def on_time(departures: list, last_day) -> bool | None:
    """Purpose:  Say whether a trade shipped on time.
    Inputs:   departures - ETD or first load date of each vessel, None when not known; last_day - last
              day of the contract shipment period.
    Output:   False when any vessel left after the last day, True when every vessel left on or before
              it, None when that is not known yet.
    Errors:   none.
    Security: none.
    Scope:    defaults Q15, Q-S4-A02-1
    """
    # Dates that are known.
    known = list(filter(None, departures))
    # Unknown without a date on both sides.
    if not known or last_day is None:
        # Unknown.
        return None
    # One late vessel makes the contract late.
    if max(known) > last_day:
        # Late.
        return False
    # On time only when every vessel's date is known.
    return True if len(known) == len(departures) else None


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
        "tc": tc_terms(ids),
        "commodityIds": master_ids(),
        "commodityNames": dict(Commodity.objects.values_list("pk", "description")),
    }
    # Parts.
    return [(trade, trade_part(trade, lookups)) for trade in trades]
