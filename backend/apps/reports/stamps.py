"""Module: reports / date stamps of the consolidated MIS view.
When the TC email arrived, when steps 1 to 3 were approved, and when an LC draft of the trade was
first submitted and first sent to the bank. An approval date is given only while that step is still
approved: after a step is reopened its date is empty until it is approved again.
Scope: BRD S6-F17; default Q-S6-F17-1
"""

from collections import defaultdict

from django.db.models import Min, Q
from django.utils import timezone

from apps.core.models import AuditEntry
from apps.lc.models import LCApplication
from apps.mailbox.models import DocumentKind, InboundEmail

# Approval sentences the step engine writes, by date stamp (apps/trades/steps.py STEP_NAMES).
APPROVALS = {
    "tcConfirmed": "Approved trade confirmation",
    "contractConfirmed": "Approved sales contract",
    "vesselApproved": "Approved vessel and compliance",
}
# Trade-level LC stamps: the first LC draft submitted and the first pack sent to the bank.
LC_STAMPS = ("lcSubmitted", "lcSent")
# LC states in which a draft is still submitted, and still sent.
SUBMITTED, SENT = ("submitted", "approved", "sent", "issued"), ("sent", "issued")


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
        dates[ref][stamp_of[note]] = minutes(at)
    # Plain dict.
    return dict(dates)


def lc_stamps(trade_ids: list[int]) -> dict[int, dict]:
    """Purpose:  When an LC draft of each trade was first submitted and first sent to the bank.
    Inputs:   trade_ids - trade ids.
    Output:   {trade id: {"lcSubmitted": ISO time or None, "lcSent": ISO time or None}}; drafts that
              were returned, put on hold or cancelled do not count.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17 (time stamps of the LC steps)
    """
    # Earliest times over the LC drafts that still stand, in one query.
    rows = (
        LCApplication.objects.filter(trade_id__in=trade_ids)
        .values("trade_id")
        .annotate(
            submitted=Min("submitted_at", filter=Q(status__in=SUBMITTED)),
            sent=Min("sent_at", filter=Q(status__in=SENT)),
        )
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
    return {row["trade_id"]: minutes(row["first"]) for row in rows}


def dates_of(trade_id: int, lookups: dict, approved: dict[str, bool]) -> dict:
    """Purpose:  The trade-level date stamps of a MisRow (steps 1 to 3, and the first LC submitted and sent).
    Inputs:   trade_id - trade id; lookups - batch results; approved - stamp to True while that step
              is approved.
    Output:   {"tcReceived", "tcConfirmed", "contractConfirmed", "vesselApproved", "lcSubmitted",
              "lcSent"}; missing ones, and those of a reopened step, are None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17; default Q-S6-F17-1
    """
    # Approval stamps of this trade.
    stamps = lookups["approvals"].get(str(trade_id), {})
    # LC stamps of this trade.
    lc = lookups["lc"].get(trade_id, {})
    # Received date first, then the approvals that still stand, then the LC stamps.
    return (
        {"tcReceived": lookups["received"].get(trade_id)}
        | {key: stamps.get(key) if approved[key] else None for key in APPROVALS}
        | {key: lc.get(key) for key in LC_STAMPS}
    )
