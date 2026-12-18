"""Module: vessels / record lookups shared by the Step 3 modules.
Finds a trade's current nomination, compares vessel names the agreed way and turns stored dates
into screen text. Every Step 3 module reads nominations through here, so the rules live in one place.
Scope: SOW step 3; BRD S3-F01, S3-F09; defaults Q-S3-F01-1, Q-S3-F01-2
"""

import re
from datetime import UTC, date, datetime, time

from apps.trades.models import Trade
from apps.trades.values import single_date
from apps.vessels.models import VesselNomination

# A leading "MT" or "MV" (with or without dots) is not part of the name (Q-S3-F01-2).
NAME_PREFIX = re.compile(r"^m\s?[./]?\s?[tv]\.?\s+", re.IGNORECASE)
# Nominations that are still in play for their trade.
LIVE = (VesselNomination.Status.PENDING, VesselNomination.Status.APPROVED)


def plain_name(name: str) -> str:
    """Purpose:  Normalise a vessel name: no leading MT or MV, no case, no spaces.
    Inputs:   name - the vessel name as written.
    Output:   the normalised name; "" for an empty name.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-2 ('MT TEST STAR' matches 'Test Star'; 'VSL' matches nothing)
    """
    # Drop the prefix, then every space, then the case.
    return "".join(NAME_PREFIX.sub("", (name or "").strip()).split()).upper()


def is_named(nomination: VesselNomination, wanted: str) -> bool:
    """Purpose:  Say whether a nomination carries a vessel name, compared the agreed way.
    Inputs:   nomination - the nomination; wanted - a name already passed through plain_name.
    Output:   True on a match; an empty name never matches.
    Errors:   none.
    Security: none.
    Scope:    default Q-S3-F01-2
    """
    # Exact match after normalising.
    return bool(wanted) and plain_name(nomination.vessel_name) == wanted


def current_nomination(trade: Trade | None) -> VesselNomination | None:
    """Purpose:  The trade's nomination in play: the newest one pending or approved.
    Inputs:   trade - the trade, or None.
    Output:   the nomination, or None when the trade has none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3
    """
    # Newest of those in play.
    return next(iter(in_play(trade)), None)


def in_play(trade: Trade | None) -> list[VesselNomination]:
    """Purpose:  Every vessel of a trade that is pending or approved, newest first.
    Inputs:   trade - the trade, or None.
    Output:   the nominations; more than one only when a user said the contract ships on several vessels.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # No trade, no nomination.
    if trade is None or trade.pk is None:
        # Nothing to find.
        return []
    # Live ones.
    live = [item for item in trade.nominations.all() if item.status in LIVE]
    # Newest first; sorted here so the trade list can read all vessels at once.
    return sorted(live, key=lambda item: -item.pk)


def as_datetime(value: str) -> datetime | None:
    """Purpose:  Read a date text as midnight UTC on that day.
    Inputs:   value - date text as read.
    Output:   the moment, or None when no date is readable.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F08 (ETA and ETD as date stamps)
    """
    # Date part.
    day = single_date(value)
    # Midnight UTC, or None.
    return datetime.combine(day, time(), UTC) if day else None


def day_of(moment: datetime | None) -> date | None:
    """Purpose:  The calendar day of a stored moment.
    Inputs:   moment - a datetime or None.
    Output:   the date, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3
    """
    # Empty stays empty.
    return moment.date() if moment else None


def when_text(moment: datetime | None) -> str | None:
    """Purpose:  A moment as ISO text to the minute, for the screens.
    Inputs:   moment - a datetime or None.
    Output:   the text, or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3
    """
    # Empty stays empty.
    return moment.isoformat(timespec="minutes") if moment else None
