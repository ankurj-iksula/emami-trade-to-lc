"""Module: trades / trade view assembler.
Builds the Trade (list) and TradeDetail (one trade screen) shapes of frontend/src/api/types.ts.
The trade's own values come from here; every step module adds its part through register_card or
register_section, so no step builds the whole view (ADR-001).
Scope: SOW step 6 automation line 2 (consolidated stage-wise view); every step's screen
"""

from collections.abc import Callable

from django.utils import timezone

from apps.core.audit import trade_history
from apps.core.roles import can_change
from apps.trades.models import Trade
from apps.trades.steps import STEP_AREA, current_step, status_of
from apps.trades.values import first_number

# Extra list fields from step modules, for example the vessel name.
CARDS: list[Callable[[Trade], dict]] = []
# Detail sections from step modules, for example the compliance checks.
SECTIONS: list[Callable[[Trade, object], dict]] = []
# Next action shown for the open step.
NEXT_ACTION = {
    1: "Review the extracted trade confirmation",
    2: "Reconcile the sales contract",
    3: "Decide on the nominated vessel",
    4: "Approve the bank allocation",
    5: "Generate and send the LC packs",
    6: "All steps are done",
}


def register_card(builder: Callable[[Trade], dict]) -> None:
    """Purpose:  Add a step module's fields to the trade list shape.
    Inputs:   builder - gives a dict of extra fields for one trade.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # Called for every trade in lists and details.
    CARDS.append(builder)


def register_section(builder: Callable[[Trade, object], dict]) -> None:
    """Purpose:  Add a step module's section to the trade detail shape.
    Inputs:   builder - gives a dict of detail fields for one trade and user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # Called for one trade's screen.
    SECTIONS.append(builder)


def as_number(value) -> float | None:
    """Purpose:  Turn a stored number (or empty) into a plain number for the screens.
    Inputs:   value - a Decimal, number or None.
    Output:   the number, or None when nothing was read (the screen says "Not found yet").
    Errors:   none.
    Security: none.
    Scope:    ADR-001
    """
    # An empty value stays empty: a zero would look like a real figure.
    return float(value) if value is not None else None


def shipment_text(trade: Trade) -> str:
    """Purpose:  Show the shipment window as "from to" dates.
    Inputs:   trade - the trade.
    Output:   the window text; empty when unknown.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-F05 (shipment window)
    """
    # Known dates only.
    dates = [d.isoformat() for d in (trade.shipment_from, trade.shipment_to) if d]
    # One or two dates joined.
    return " to ".join(dates)


def base_card(trade: Trade, user) -> dict:
    """Purpose:  The trade's own values in the list shape.
    Inputs:   trade - the trade; user - who asks (for needsMe).
    Output:   the Trade dict.
    Errors:   none.
    Security: OWASP A01 - needsMe uses the same role rule as the API.
    Scope:    BRD S1-F01 to S1-F08, S2-F01 to S2-F05
    """
    # Terms, then progress.
    return terms_of(trade) | progress_of(trade, user)


def terms_of(trade: Trade) -> dict:
    """Purpose:  The trade's commercial terms in the list shape.
    Inputs:   trade - the trade.
    Output:   the terms part of the Trade dict.
    Errors:   none.
    Security: none.
    Scope:    BRD S1-F01 to S1-F08, S2-F01 to S2-F05
    """
    # Plain values; masters are named by id when matched.
    return {
        "id": str(trade.pk),
        "tc": trade.tc_reference,
        "supplier": str(trade.supplier_id or trade.seller_name),
        "broker": trade.broker_name,
        "commodity": trade.commodity,
        "qty": as_number(trade.quantity_mt),
        "tol": as_number(first_number(trade.tolerance)),
        "price": as_number(trade.price_per_mt),
        "origin": trade.origin,
        "basis": trade.basis,
        "shipment": shipment_text(trade),
        "payment": trade.payment_terms,
        "contractNo": trade.contract_reference,
        "loadPort": trade.load_port,
        "port": trade.discharge_port,
        "received": timezone.localdate(trade.created_at).isoformat(),
    }


def progress_of(trade: Trade, user) -> dict:
    """Purpose:  Where the trade is and who works on it, in the list shape.
    Inputs:   trade - the trade; user - who asks (for needsMe).
    Output:   the progress part of the Trade dict.
    Errors:   none.
    Security: OWASP A01 - needsMe uses the same role rule as the API.
    Scope:    SOW step 6 automation line 2 (stage-wise view)
    """
    # The open step (6 when complete).
    step = current_step(trade)
    # Progress.
    return {
        "owner": owner_name(trade),
        "current": min(step, len(STEP_AREA)),
        "status": status_of(trade),
        "doneNotes": {key: note for key, note in trade.step_notes.items() if key.isdigit()},
        "next": NEXT_ACTION[step],
        "needsMe": step in STEP_AREA and can_change(user, STEP_AREA[step]),
    }


def owner_name(trade: Trade) -> str:
    """Purpose:  The display name of the trade's owner.
    Inputs:   trade - the trade with its owner joined.
    Output:   full name, user name, or "" when nobody owns it.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-5
    """
    # Nobody yet.
    if trade.owner is None:
        # Empty.
        return ""
    # Full name, else user name.
    return trade.owner.get_full_name() or trade.owner.get_username()


def trade_card(trade: Trade, user) -> dict:
    """Purpose:  One trade in the list shape, with every step module's extra fields.
    Inputs:   trade - the trade; user - who asks.
    Output:   the Trade dict.
    Errors:   none.
    Security: none.
    Scope:    SOW step 6 automation line 2
    """
    # The trade's own values.
    card = base_card(trade, user)
    # Step modules add theirs, for example vessel and ETA.
    for builder in CARDS:
        # Later steps never overwrite earlier keys by mistake: keys are distinct by design.
        card.update(builder(trade))
    # Done.
    return card


def log_of(trade: Trade) -> list[dict]:
    """Purpose:  The trade's audit history in the screen shape, newest first.
    Inputs:   trade - the trade.
    Output:   list of {t, who, what, ref}.
    Errors:   none.
    Security: OWASP A09 - history is read only.
    Scope:    BRD S4-A08 (audit trail); every step's history panel
    """
    # Newest first, with actors.
    rows = trade_history(trade.pk).order_by("-created_at", "-pk")[:200]
    # Screen shape; the system acts with no user.
    return [
        {
            "t": row.created_at.isoformat(timespec="minutes"),
            "who": row.actor.get_username() if row.actor else "System",
            "what": row.note or row.action,
            "ref": f"{row.record_type} {row.record_id}",
        }
        for row in rows
    ]


def trade_detail(trade: Trade, user) -> dict:
    """Purpose:  Everything one trade screen needs, in the TradeDetail shape.
    Inputs:   trade - the trade; user - who asks.
    Output:   the TradeDetail dict.
    Errors:   none of its own.
    Security: none beyond the caller's view check.
    Scope:    every step's screen
    """
    # List fields first.
    detail = trade_card(trade, user)
    # Empty defaults so the screen never meets a missing key.
    detail.update(
        {"tcFields": [], "compare": [], "manualLines": [], "checks": [], "accepted": {}, "vesselEmails": []}
    )
    # Defaults for the parts added with the BRD shape.
    detail.update(
        {"documents": [], "contractFields": [], "noTc": False, "nominations": [], "pendingRevision": None}
    )
    # More defaults for later steps.
    detail.update({"financing": None, "packs": [], "log": log_of(trade)})
    # Step sections fill their parts.
    for builder in SECTIONS:
        # One step's part.
        detail.update(builder(trade, user))
    # Done.
    return detail
