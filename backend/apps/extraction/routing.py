"""Module: extraction / routing of extracted documents to step modules.
Each step module registers the document kinds it owns at start-up (AppConfig.ready). The pipeline
hands each new extraction to that module, so extraction never imports the step modules.
Scope: SOW steps 1-4
"""

from collections.abc import Callable

from django.db import transaction

# Kind to handler(extraction) function; filled at start-up.
HANDLERS: dict[str, Callable] = {}


def register(kind: str, handler: Callable) -> None:
    """Purpose:  Let a step module claim one document kind.
    Inputs:   kind - DocumentKind value; handler - function taking the new Extraction.
    Output:   none.
    Errors:   ValueError when two modules claim the same kind.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # One owner per kind.
    if HANDLERS.get(kind, handler) is not handler:
        # A programming error, caught at start-up.
        raise ValueError(f"Document kind {kind} already has a handler.")
    # Remember the owner.
    HANDLERS[kind] = handler


def route(extraction) -> bool:
    """Purpose:  Hand a new extraction to the module that owns its kind.
    Inputs:   extraction - the saved Extraction.
    Output:   True when a module took it.
    Errors:   whatever the handler raises.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Owner of the kind, if any.
    handler = HANDLERS.get(extraction.kind)
    # No owner: leave it in the review list.
    if handler is None:
        # Not taken.
        return False
    # Record and email link together, or neither (no half-made trade on a failure).
    with transaction.atomic():
        # Owner creates or updates its business record.
        record = handler(extraction)
        # The email belongs to the record's trade from now on.
        link_email(extraction, getattr(record, "trade", None))
    # Taken.
    return True


def link_email(extraction, trade) -> None:
    """Purpose:  Link the email of a routed reading to its trade, when it has none yet.
    Inputs:   extraction - the routed reading; trade - the trade of the record made, or None.
    Output:   none.
    Errors:   none.
    Security: none; an email already linked is never moved here.
    Scope:    BRD S1-W05 (documents of a trade)
    """
    # The email, if the reading came from one.
    email = extraction.email
    # Only an unlinked email with a known trade.
    if email is not None and trade is not None and email.trade_id is None:
        # Link and save one column.
        email.trade = trade
        # Save.
        email.save(update_fields=["trade"])
