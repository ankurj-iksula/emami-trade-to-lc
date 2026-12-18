"""Module: plan / one change of the LC plan at a time.
Two people can act at the same moment. The plan is locked first, then the trades with open LC lines, and only
then the lines are read, so that a line given to the bank by one person is never saved over by the other.
Scope: decision D32
"""

from django.db import connection
from django.db.models import Q

from apps.core.values import as_dict, record_id
from apps.plan.models import LCLine
from apps.trades.models import Trade

# Waits for the plan lock of the database; the number is only used here.
TAKE_LOCK = "SELECT pg_advisory_xact_lock(740031)"


def named_trades(body: dict) -> list[int]:
    """Purpose:  The trades a request names.
    Inputs:   body - the request.
    Output:   trade ids; 0 for a missing one.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # On the request itself, or in the changes of a line.
    return [record_id(body.get("trade")), record_id(as_dict(body.get("changes")).get("trade"))]


def lock_plan(*trades: int) -> None:
    """Purpose:  Wait until nobody else changes the plan, then hold it until the transaction ends.
    Inputs:   trades - ids of trades that get a line.
    Output:   none.
    Errors:   TransactionManagementError outside of a transaction.
    Security: OWASP A04 - the lock is taken before any line is read; a trade command holds its trade row, so
              the two never overlap.
    Scope:    decisions D31, D32
    """
    # SQLite allows one writer anyway.
    if connection.vendor == "postgresql":
        # One statement.
        with connection.cursor() as cursor:
            # Held until the transaction ends.
            cursor.execute(TAKE_LOCK)
    # Trades whose lines can still change.
    lines = LCLine.objects.filter(removed=False, given_on__isnull=True, trade__isnull=False)
    # These and the named ones, always in the same order.
    rows = Trade.objects.filter(Q(pk__in=lines.values("trade")) | Q(pk__in=trades)).order_by("pk")
    # Read, which locks them.
    list(rows.select_for_update().values_list("pk", flat=True))
