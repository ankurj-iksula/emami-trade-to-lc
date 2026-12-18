"""Module: vessels / one contract on several vessels.
A new nomination takes the place of the open one, unless a user says that the contract ships on both:
the command keepVessel puts the earlier vessel back in play beside the new one. From then on a new
nomination joins the others and the user turns down the one that falls away. Each vessel has its own
fields, checklist and timeline; Step 3 is approved for all of them together.
Scope: BRD S3-A02, S4-A02, S4-F10; default Q-S4-A02-1
"""

from apps.core.engines.commands import refuse
from apps.core.errors import NotFound
from apps.trades.models import Trade
from apps.vessels.models import VesselNomination
from apps.vessels.records import LIVE, in_play


def vessel_label(nomination: VesselNomination) -> str:
    """Purpose:  The name a message uses for a vessel.
    Inputs:   nomination - the nomination.
    Output:   the vessel name, or "Vessel without a name".
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # As written.
    return nomination.vessel_name or "Vessel without a name"


def open_nomination(trade: Trade, named: VesselNomination | None = None) -> VesselNomination:
    """Purpose:  The vessel in play a command is about.
    Inputs:   trade - the trade; named - the nomination of this trade the command names, or None.
    Output:   the nomination.
    Errors:   NotFound when none is in play, or the named one is not; InvalidTransition when the trade
              has several and the command names none.
    Security: OWASP A04 - the system never guesses between two vessels.
    Scope:    SOW step 3; default Q-S4-A02-1
    """
    # The vessels the command can mean.
    fits = in_play(trade) if named is None else [named] if is_live(named) else []
    # None.
    if not fits:
        # Plain message.
        raise NotFound(code="NOMINATION_NOT_FOUND", message="No vessel is nominated for this trade yet.")
    # More than one.
    if len(fits) > 1:
        # 409.
        refuse("This contract ships on more than one vessel. Choose the vessel.", code="VESSEL_NOT_NAMED")
    # That one.
    return fits[0]


def keep(trade: Trade, nomination: VesselNomination) -> str:
    """Purpose:  Put a substituted vessel back in play: beside the vessel that took its place, or alone
              when that one was turned down.
    Inputs:   trade - the trade, with Step 3 not approved yet; nomination - the substituted one.
    Output:   audit sentence.
    Errors:   InvalidTransition when it was not substituted.
    Security: OWASP A04 - only a user decides that a contract ships on several vessels.
    Scope:    default Q-S4-A02-1
    """
    # The other vessels.
    others = in_play(trade)
    # Only a vessel another one replaced.
    if nomination.status != VesselNomination.Status.REPLACED:
        # 409.
        refuse("Only a vessel that another one replaced can be kept.", code="VESSEL_NOT_REPLACED")
    # Open for review again, beside the others.
    nomination.status, nomination.kept = VesselNomination.Status.PENDING, bool(others)
    # Save.
    nomination.save(update_fields=["status", "kept", "updated_at"])
    # No later nomination takes the place of one of them.
    trade.nominations.filter(pk__in=[item.pk for item in others]).update(kept=True)
    # Alone again.
    if not others:
        # Audit sentence.
        return f"The contract ships on {vessel_label(nomination)} again"
    # Every vessel by name.
    names = " and ".join(vessel_label(item) for item in [nomination, *others])
    # Audit sentence.
    return f"This contract ships on more than one vessel: {names}"


def replace_earlier(trade: Trade) -> None:
    """Purpose:  Mark the one pending vessel of a trade as substituted before a new one is linked.
    Inputs:   trade - the trade.
    Output:   none; nothing changes when a user kept several vessels, also when one of them was turned
              down since, because only a user knows which one falls away.
    Errors:   none.
    Security: none (the earlier nomination is kept).
    Scope:    BRD S3-O01; default Q-S4-A02-1
    """
    # Vessels in play.
    vessels = in_play(trade)
    # Pending ones that no user kept beside another.
    ids = [item.pk for item in vessels if item.status == VesselNomination.Status.PENDING and not item.kept]
    # One vessel: the new one takes its place.
    if len(vessels) == 1:
        # Kept as substituted.
        trade.nominations.filter(pk__in=ids).update(status=VesselNomination.Status.REPLACED)


def decided(trade: Trade) -> bool:
    """Purpose:  Say whether a vessel of the trade is approved.
    Inputs:   trade - the trade.
    Output:   True when at least one is.
    Errors:   none.
    Security: none.
    Scope:    default Q6
    """
    # Step 3 approves all of them together.
    return any(item.status == VesselNomination.Status.APPROVED for item in in_play(trade))


def is_live(nomination: VesselNomination) -> bool:
    """Purpose:  Say whether a nomination is in play.
    Inputs:   nomination - the nomination.
    Output:   True when it is pending or approved.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # Pending or approved.
    return nomination.status in LIVE
