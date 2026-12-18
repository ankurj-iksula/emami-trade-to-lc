"""Module: financing / closed financing requests.
When the seller replaces the vessel, the old vessel's Financing Request is closed (stored status
SUBSTITUTED) and a new one is opened. The screen shows a closed request as "closed" with a plain
reason and the time it was closed, and no financing command may change a closed request.
Scope: SOW step 4, BRD S4-M04; default Q-S4-M04-1
"""

from django.db.models import F
from django.utils import timezone

from apps.core.engines.commands import refuse
from apps.financing.models import FinancingRequest
from apps.financing.records import LIVE
from apps.trades.models import Trade

# Plain reason shown for a request closed by a vessel substitution.
CLOSED_REASON = "The vessel was replaced. A new financing request was opened."
# Plain refusal for any command on a closed request.
CLOSED_MESSAGE = "This financing request is closed because the vessel was replaced. It cannot be changed."
# Stored status of a closed request.
CLOSED = FinancingRequest.Status.SUBSTITUTED


def local_time(value) -> str | None:
    """Purpose:  A time as ISO local time to the minute.
    Inputs:   value - an aware datetime or None.
    Output:   the text or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 4
    """
    # Empty stays empty.
    return timezone.localtime(value).isoformat(timespec="minutes") if value else None


def closed_state(request: FinancingRequest) -> dict:
    """Purpose:  The closedReason and closedAt keys of one request.
    Inputs:   request - a live or closed request.
    Output:   {"closedReason", "closedAt"}; both null while the request is live.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # A live request is not closed.
    if request.status != CLOSED:
        # Both null.
        return {"closedReason": None, "closedAt": None}
    # Plain reason and local time.
    return {"closedReason": CLOSED_REASON, "closedAt": local_time(request.closed_at)}


def newest_closed(trade: Trade) -> FinancingRequest | None:
    """Purpose:  The trade's newest closed request, shown when the trade has no live one.
    Inputs:   trade - the trade.
    Output:   the request with its vessel joined, or None.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # Newest closed first.
    return (
        FinancingRequest.objects.filter(trade=trade, status=CLOSED)
        .select_related("nomination")
        .order_by(F("closed_at").desc(nulls_last=True), "-created_at", "-pk")
        .first()
    )


def refuse_closed(trade: Trade, body: dict) -> None:
    """Purpose:  Stop a financing command that would change a closed request.
    Inputs:   trade - the trade; body - the command body, with the optional "request" id.
    Output:   none.
    Errors:   InvalidTransition (409) when the body names a closed request of the trade, or when the
              trade has no live request and a closed one.
    Security: OWASP A04 - a closed request is kept for the record and never changed.
    Scope:    default Q-S4-M04-1
    """
    # The trade's requests.
    requests = FinancingRequest.objects.filter(trade=trade)
    # Named and closed, or nothing live left.
    if names_closed(requests, body) or only_closed(requests):
        # 409.
        refuse(CLOSED_MESSAGE, code="FINANCING_CLOSED")


def names_closed(requests, body: dict) -> bool:
    """Purpose:  Tell whether a command body names a closed request of the trade.
    Inputs:   requests - the trade's requests; body - the command body, with the optional "request" id.
    Output:   True when the named request is closed.
    Errors:   none.
    Security: OWASP A03 - only a whole number is looked up.
    Scope:    default Q-S4-M04-1
    """
    # The request the screen names, if any.
    named = str(body.get("request") or "")
    # A closed request of this trade.
    return named.isdigit() and requests.filter(pk=int(named), status=CLOSED).exists()


def only_closed(requests) -> bool:
    """Purpose:  Tell whether the trade has closed requests and no live one.
    Inputs:   requests - the trade's requests.
    Output:   True when every request left is closed.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-M04-1
    """
    # Nothing live, and something closed.
    return not requests.filter(status__in=LIVE).exists() and requests.filter(status=CLOSED).exists()


def run_open(handler, trade: Trade, body: dict, user) -> str:
    """Purpose:  Run a financing command after making sure it does not change a closed request.
    Inputs:   handler - the command handler; trade; body - the command body; user - who sends it.
    Output:   the handler's audit sentence.
    Errors:   InvalidTransition (409) from refuse_closed; anything the handler raises.
    Security: OWASP A04 - one check in front of every financing command.
    Scope:    default Q-S4-M04-1
    """
    # Closed requests are never changed.
    refuse_closed(trade, body)
    # The command itself.
    return handler(trade, body, user)
