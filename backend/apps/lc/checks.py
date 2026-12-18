"""Module: lc / what stops an LC draft.
The reasons an LC cannot be created, generated or submitted, each as a plain sentence for the
screen. The system blocks and names what is missing; it never fills a gap itself.
Scope: BRD S5-A01, S5-A04, S5-A09, S5-F10, S5-F17..S5-F22; defaults Q-S5-A04-1, Q-S5-D08-1,
       Q-S5-F10-1, Q-S5-F17-1, Q-S5-F18-1, Q-S5-F19-1, Q-S5-F20-1, Q-S5-F22-1
"""

from django.utils import timezone

from apps.lc import fields
from apps.lc.sources import clauses_of

# Declaration checks: (test on the draft, sentence when it fails).
DECLARATION_CHECKS = (
    (lambda app: app.fema_confirmed, "Confirm the FEMA declaration."),
    (lambda app: bool(app.ogl_status), "Set the OGL status."),
    (lambda app: app.insurance_value is not None, "Enter the insurance value."),
    (lambda app: bool(app.policy_ref), "Attach the marine insurance policy copy."),
)


def contract_blocks(trade) -> list[str]:
    """Purpose:  Reasons no LC can be made for a trade at all.
    Inputs:   trade - the trade.
    Output:   plain sentences; empty when LC creation may go on.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F04, S5-F10, S5-F22; defaults Q-S5-F10-1, Q-S5-F22-1
    """
    # Each rule with its sentence.
    rules = (
        (trade.currency != "USD", f"The contract is priced in {trade.currency}. LCs are opened in USD only."),
        (not trade.price_per_mt, "The contract has no price per MT."),
        (
            not clauses_of(trade.supplier)["46A"],
            "The supplier has no documents required (46A) in the Supplier Master. Ask the admin to add them.",
        ),
    )
    # Sentences of the rules that apply.
    return [sentence for failed, sentence in rules if failed]


def template_block(bank) -> str | None:
    """Purpose:  Say whether a bank has no document templates to build its pack from.
    Inputs:   bank - the Bank Master row.
    Output:   the sentence naming what is missing, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W07, S5-A04; default Q-S5-A04-1 (another bank's templates are never used)
    """
    # Active templates of this bank only.
    if bank.templates.filter(is_active=True).exists():
        # Nothing missing.
        return None
    # Plain sentence.
    return f"{bank} has no document templates in the Bank Master. Ask the admin to add them."


def quote_block(app) -> str | None:
    """Purpose:  Say whether the approved quote of the draft's bank has expired.
    Inputs:   app - the LC application.
    Output:   the sentence, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F20; default Q-S5-F20-1
    """
    # Quote of the allocation, if any.
    quote = getattr(app.allocation, "quote", None)
    # Last valid day, if known.
    valid = getattr(quote, "valid_until", None)
    # Only a known date in the past blocks.
    if valid is None or valid >= timezone.localdate():
        # Nothing to say.
        return None
    # Plain sentence.
    return f"The quote from {app.bank} expired on {valid.isoformat()}. Treasury must confirm it again first."


def declaration_gaps(app) -> list[str]:
    """Purpose:  The declarations still missing on a draft.
    Inputs:   app - the LC application.
    Output:   plain sentences.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F17, S5-F18, S5-F19, S5-D08; defaults Q-S5-F17-1..Q-S5-F19-1, Q-S5-D08-1
    """
    # Failed checks only.
    return [sentence for test, sentence in DECLARATION_CHECKS if not test(app)]


def submit_problems(app, base: dict) -> list[str]:
    """Purpose:  Every reason a draft cannot be submitted for approval yet.
    Inputs:   app - the LC application; base - its source values.
    Output:   plain sentences; empty when it may be submitted.
    Errors:   none.
    Security: OWASP A04 - nothing incomplete reaches the approver.
    Scope:    BRD S5-A09, S5-F17..S5-F19; defaults Q-S5-A05-2, Q-S5-F16-1
    """
    # Documents must be current.
    problems = [] if app.generated_at else ["Generate the pack documents first."]
    # Empty required fields.
    missing = fields.missing_of(app, base)
    # One sentence for all of them.
    problems += [f"Fill in: {', '.join(missing)}."] if missing else []
    # Declarations, then the expired quote.
    return problems + declaration_gaps(app) + [text for text in (quote_block(app),) if text]
