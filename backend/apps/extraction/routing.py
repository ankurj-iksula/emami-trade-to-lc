"""Module: extraction / routing of extracted documents to step modules.
Each step module registers the document kinds it owns at start-up (AppConfig.ready). The pipeline
hands each new extraction to that module, so extraction never imports the step modules.
Scope: SOW steps 1-4
"""

from collections.abc import Callable

from django.db import transaction

# Kind to handler(extraction) function; filled at start-up.
HANDLERS: dict[str, Callable] = {}
# Kind to detach(extraction, user) function: undoes the record a reading made, before a new link.
DETACHERS: dict[str, Callable] = {}
# Called as recogniser(email) before the AI; gives a document kind or None.
RECOGNISERS: list[Callable] = []
# Called as hook(trade, user) after a document or a user changed a trade; user is None for a document.
TRADE_CHANGED: list[Callable] = []


def recognise(email) -> str | None:
    """Purpose:  Let the step modules recognise an email by rules, before the AI is asked.
    Inputs:   email - the stored email.
    Output:   the document kind, or None.
    Errors:   none.
    Security: none.
    Scope:    decision D31 (the LC plan is recognised by its file)
    """
    # The first module that knows it.
    return next(filter(None, (recogniser(email) for recogniser in RECOGNISERS)), None)


def trade_changed(trade, user=None) -> None:
    """Purpose:  Tell the step modules that something on a trade changed.
    Inputs:   trade - the trade, or None; user - who, or None for a document.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D33 (later steps follow the trade from the start)
    """
    # Nothing to follow without a trade.
    for hook in TRADE_CHANGED if trade is not None else ():
        # One module's work.
        hook(trade, user)


def register_detacher(kind: str, detach: Callable) -> None:
    """Purpose:  Let a step module say how a reading is taken off its trade again.
    Inputs:   kind - DocumentKind value; detach - function(extraction, user); it refuses when the
              record is already approved and does nothing when the reading made no record.
    Output:   none.
    Errors:   ValueError when two modules claim the same kind.
    Security: OWASP A04 - an approved record is never moved.
    Scope:    defaults Q3, Q-S3-A06-1 (a user corrects a wrong link)
    """
    # One owner per kind.
    if DETACHERS.get(kind, detach) is not detach:
        # A programming error, caught at start-up.
        raise ValueError(f"Document kind {kind} already has a detacher.")
    # Remember the owner.
    DETACHERS[kind] = detach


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
        # Later steps follow.
        trade_changed(getattr(record, "trade", None))
    # Taken.
    return True


def link_email(extraction, trade) -> None:
    """Purpose:  Link the email or the uploaded file of a routed reading to its trade.
    Inputs:   extraction - the routed reading; trade - the trade of the record made, or None.
    Output:   none.
    Errors:   none.
    Security: none; a document already linked is never moved here.
    Scope:    BRD S1-W05 (documents of a trade)
    """
    # The email, else the file uploaded by hand.
    document = extraction.email or extraction.attachment
    # Only an unlinked document with a known trade.
    if document is not None and trade is not None and document.trade_id is None:
        # Link and save one column.
        document.trade = trade
        # Save.
        document.save(update_fields=["trade"])
