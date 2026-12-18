"""Module: lc / what stops an LC draft.
The reasons an LC cannot be created, generated or submitted, each as a plain sentence for the
screen. The system blocks and names what is missing; it never fills a gap itself.
Scope: BRD S5-A01, S5-A04, S5-A09, S5-F10, S5-F17..S5-F22; defaults Q-S5-A04-1, Q-S5-D08-1,
       Q-S5-F10-1, Q-S5-F17-1, Q-S5-F18-1, Q-S5-F19-1, Q-S5-F20-1, Q-S5-F22-1
"""

from django.utils import timezone

from apps.extraction import review
from apps.lc import fema, fields
from apps.lc.files import without_pdf
from apps.lc.sources import clauses_of, contract_values
from apps.trades.currency import currency_in

# Declaration checks: (test on the draft, sentence when it fails).
DECLARATION_CHECKS = (
    (lambda app: app.fema_confirmed, "Confirm the FEMA declaration."),
    (lambda app: bool(app.ogl_status), "Set the OGL status."),
    (lambda app: bool(app.insurance_value), "Enter the insurance value."),
    (lambda app: bool(app.policy_ref), "Attach the marine insurance policy copy."),
)


def price_text(trade) -> str:
    """Purpose:  The price as the trade's documents write it.
    Inputs:   trade - the trade.
    Output:   the contract's price text, else the Trade Confirmation's; "" when neither was read.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F10; default Q-S5-F10-1
    """
    # Contract first.
    written = contract_values(trade).get("price", "")
    # The confirmation's reading, if any.
    reading = getattr(getattr(trade, "confirmation", None), "extraction", None)
    # Its price when the contract states none.
    return written or (review.values_of(reading).get("price", "") if reading else "")


def currency_block(trade) -> str | None:
    """Purpose:  Say whether the contract currency stops the LC.
    Inputs:   trade - the trade.
    Output:   the sentence, or None when the price is in US dollars.
    Errors:   none.
    Security: OWASP A04 - a missing or unknown currency is never taken as US dollars.
    Scope:    BRD S5-F10; default Q-S5-F10-1
    """
    # The price as written.
    written = price_text(trade)
    # Its currency; a trade whose price was never read has the currency stored on the trade.
    code = currency_in(written) if written else trade.currency
    # Not stated, or not known.
    if code is None:
        # Plain sentence with the way out.
        return (
            f'The contract price "{written[:80]}" names no currency the system knows. LCs are opened in USD '
            "only. Reopen Step 2 and write the price with its currency, for example USD 1,000.00 per MT."
        )
    # Any other currency.
    return None if code == "USD" else f"The contract is priced in {code}. LCs are opened in USD only."


def contract_blocks(trade) -> list[str]:
    """Purpose:  Reasons no LC can be made for a trade at all.
    Inputs:   trade - the trade.
    Output:   plain sentences; empty when LC creation may go on.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F04, S5-F10, S5-F22; defaults Q-S5-F10-1, Q-S5-F22-1
    """
    # The currency rule.
    currency = currency_block(trade)
    # Each rule with its sentence.
    rules = (
        (currency, currency),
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
    """Purpose:  Say whether the funding quote of the line has ended.
    Inputs:   app - the LC application.
    Output:   the sentence, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F20; default Q-S5-F20-1
    """
    # Quote of the line, if any.
    quote = getattr(app.line, "quote", None)
    # Last valid day, if known.
    valid = getattr(quote, "valid_until", None)
    # Only a known date in the past blocks.
    if valid is None or valid >= timezone.localdate():
        # Nothing to say.
        return None
    # Plain sentence.
    return f"The funding quote ended on {valid.isoformat()}. Finance must get a new one first."


def declaration_gaps(app) -> list[str]:
    """Purpose:  The declarations still missing on a draft.
    Inputs:   app - the LC application.
    Output:   plain sentences.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F17, S5-F18, S5-F19, S5-D08; defaults Q-S5-F17-1..Q-S5-F19-1, Q-S5-D08-1
    """
    # Failed checks, then what the FEMA form asks for.
    return [sentence for test, sentence in DECLARATION_CHECKS if not test(app)] + fema.gaps(app)


def pdf_gaps(app) -> list[str]:
    """Purpose:  Say which documents of a generated pack have no PDF.
    Inputs:   app - the LC application.
    Output:   one sentence, or an empty list.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W16, S5-M05; default Q-S5-M05-1 (each document as Word and PDF)
    """
    # Documents with a Word file only.
    names = ", ".join(without_pdf(app))
    # What to do about it.
    advice = "Generate the pack again; if it stays missing, ask the admin to check the PDF service."
    # One sentence for all.
    return [f"The PDF is missing for: {names}. {advice}"] if names else []


def open_items(app, base: dict) -> list[str]:
    """Purpose:  Everything that is not complete on a pack.
    Inputs:   app - the LC application; base - its source values.
    Output:   sentences; empty when the pack is complete.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09, S5-F17 to S5-F19
    """
    # Documents first.
    problems = [] if app.generated_at else ["Generate the pack documents first."]
    # Required fields without a value.
    missing = fields.missing_of(app, base)
    # Named.
    problems += [f"Fill in: {', '.join(missing)}."] if missing else []
    # Files and declarations.
    return problems + pdf_gaps(app) + declaration_gaps(app)


def submit_problems(app, base: dict) -> list[str]:
    """Purpose:  Every reason a draft cannot be submitted for approval yet.
    Inputs:   app - the LC application; base - its source values.
    Output:   sentences; empty when it can be submitted.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09, S5-F17 to S5-F20
    """
    # Complete, and with a quote that is still valid.
    return open_items(app, base) + [text for text in (quote_block(app),) if text]
