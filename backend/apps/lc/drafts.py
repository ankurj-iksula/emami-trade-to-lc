"""Module: lc / making LC drafts, holding them and closing Step 5.
createLc makes one draft per bank of the approved Treasury allocation, filled with the tranche's
locked values. A reopened earlier step puts the drafts on hold (see remake.py). Step 5 is ready when
every live LC is issued.
Scope: BRD S5-A01, S5-A02, S5-A03, S5-W02, S5-W06, S5-M06; defaults Q-S5-A02-1, Q-S5-A03-1,
       Q-S5-A04-1, Q-S5-A04-3
"""

from decimal import Decimal

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.financing.models import BankAllocation, FinancingRequest
from apps.lc import checks
from apps.lc.models import LCApplication
from apps.lc.packs import Status, live_of
from apps.lc.sources import contract_values, last_shipment_day
from apps.trades import steps

# Rounding of LC amounts.
CENT = Decimal("0.01")
# Why drafts go on hold when an earlier step is reopened.
HOLD_REASON = "An earlier step was reopened. Make the drafts again once the allocation is approved."


def approved_lines(trade):
    """Purpose:  The bank lines with a quantity of every approved request: one request for each vessel.
    Inputs:   trade - the trade.
    Output:   queryset of BankAllocation rows, with bank and vessel joined, in the order of the vessels.
    Errors:   none.
    Security: OWASP A04 - no LC before Treasury approval.
    Scope:    BRD S5-A01, S5-M06; default Q-S4-A02-1
    """
    # Approved requests only, and lines still active.
    lines = BankAllocation.objects.filter(
        request__trade=trade,
        request__status=FinancingRequest.Status.APPROVED,
        active=True,
        allocated_mt__gt=0,
    )
    # First vessel first.
    return lines.select_related("bank", "request__nomination").order_by("request_id", "pk")


def line_name(line: BankAllocation) -> str:
    """Purpose:  The name of a bank line in a message.
    Inputs:   line - the bank line with its bank and vessel.
    Output:   the bank; with the vessel when Treasury split the contract over vessels.
    Errors:   none.
    Security: none.
    Scope:    default Q-S4-A02-1
    """
    # Only a split contract needs the vessel.
    if line.request.vessel_mt is None:
        # The bank alone.
        return str(line.bank)
    # Both.
    return f"{line.bank} ({line.request.nomination.vessel_name})"


def quote_values(allocation: BankAllocation) -> dict:
    """Purpose:  Funding code, confirmation cost and tenor from the bank's quote.
    Inputs:   allocation - the bank line.
    Output:   the draft columns; empty when the bank has no usable quote.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F20, S5-F21, S5-W02
    """
    # The quote, unless declined.
    quote = getattr(allocation, "quote", None)
    # No usable quote.
    if quote is None or quote.status == "declined":
        # Nothing to copy.
        return {}
    # Locked values.
    return {
        "funding_code": quote.funding_code,
        "confirmation_pct": quote.confirmation_cost_pct,
        "tenor_days": quote.tenor_days,
    }


def draft_values(trade, allocation: BankAllocation) -> dict:
    """Purpose:  The locked values of a new draft for one bank line.
    Inputs:   trade - the trade; allocation - the bank line.
    Output:   column values for LCApplication.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A03, S5-F03, S5-F07, S5-F09, S5-F10; defaults Q-S5-F09-1, Q-S5-A04-2
    """
    # Vessel of the request.
    nomination = allocation.request.nomination
    # Tranche quantity.
    quantity = allocation.allocated_mt
    # Values; 32B is quantity x price, tolerance only in 39A.
    return {
        "trade": trade,
        "allocation": allocation,
        "bank": allocation.bank,
        "quantity_mt": quantity,
        "amount": (quantity * trade.price_per_mt).quantize(CENT),
        "currency": trade.currency,
        "vessel_name": nomination.vessel_name,
        "vessel_imo": nomination.imo_number,
        "latest_shipment_date": last_shipment_day(contract_values(trade)),
        **quote_values(allocation),
    }


def open_lines(trade) -> list:
    """Purpose:  The approved bank lines with quantity that have no live draft yet.
    Inputs:   trade - the trade.
    Output:   the BankAllocation rows, with bank and nomination loaded.
    Errors:   InvalidTransition when the allocation is not approved.
    Security: none.
    Scope:    BRD S5-A03; default Q-S5-A02-1
    """
    # Nothing approved yet.
    if not trade.financing_requests.filter(status=FinancingRequest.Status.APPROVED).exists():
        # Plain sentence.
        refuse("Treasury has not approved the bank allocation yet.", code="ALLOCATION_NOT_APPROVED")
    # Lines that already have a live draft.
    taken = set(live_of(trade).values_list("allocation_id", flat=True))
    # The rest.
    return [line for line in approved_lines(trade) if line.pk not in taken]


def make_drafts(trade) -> tuple[list[str], list[str]]:
    """Purpose:  Make a draft for every approved bank line that has no live draft.
    Inputs:   trade - the trade.
    Output:   (banks with a new draft, banks skipped for missing templates).
    Errors:   InvalidTransition when the allocation is not approved.
    Security: none.
    Scope:    BRD S5-A03; defaults Q-S5-A02-1, Q-S5-A04-1 (other banks still get drafts)
    """
    # Names of both groups.
    made, skipped = [], []
    # Each open line.
    for line in open_lines(trade):
        # A bank without templates is skipped.
        if checks.template_block(line.bank):
            # Named in the message.
            skipped.append(line_name(line))
            # Next line.
            continue
        # Locked values from the sources.
        LCApplication.objects.create(**draft_values(trade, line))
        # Named in the message.
        made.append(line_name(line))
    # Names for the message.
    return made, skipped


def made_sentence(made: list[str], skipped: list[str]) -> str:
    """Purpose:  The audit sentence after drafts are made.
    Inputs:   made - banks with new drafts; skipped - banks without templates.
    Output:   the sentence.
    Errors:   none.
    Security: none.
    Scope:    default Q-S5-A04-1 (the message names the missing templates)
    """
    # Drafts made.
    sentence = f"Made LC drafts for {', '.join(made)}"
    # Banks left out.
    return sentence + (f". No draft for {', '.join(skipped)}: no document templates" if skipped else "")


def create_drafts(trade) -> str:
    """Purpose:  Make the drafts after the contract checks, or say why none could be made.
    Inputs:   trade - the trade.
    Output:   the audit sentence.
    Errors:   InvalidTransition when blocked or when nothing is left to make.
    Security: none.
    Scope:    BRD S5-A02, S5-A03; defaults Q-S5-F10-1, Q-S5-F22-1, Q-S5-A04-1
    """
    # Contract-wide blocks.
    blocks = checks.contract_blocks(trade)
    # Nothing is made while one applies.
    if blocks:
        # All reasons.
        refuse(" ".join(blocks), code="LC_BLOCKED")
    # Drafts.
    made, skipped = make_drafts(trade)
    # Nothing made.
    if not made:
        # Why.
        refuse(nothing_made(skipped), code="LC_NOT_MADE")
    # Audit sentence.
    return made_sentence(made, skipped)


def nothing_made(skipped: list[str]) -> str:
    """Purpose:  Why no draft was made.
    Inputs:   skipped - banks without templates.
    Output:   the sentence.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S5-A02-1, Q-S5-A04-1
    """
    # Only template gaps.
    if skipped:
        # Name them.
        return f"No LC draft could be made. These banks have no document templates: {', '.join(skipped)}."
    # Every line already has a draft.
    return "LC drafts already exist for every bank of the allocation."


def create_lc(trade, _body: dict, _user) -> str:
    """Purpose:  Command createLc: one LC draft per bank of the approved allocation.
    Inputs:   trade; _body, _user - unused.
    Output:   the audit sentence.
    Errors:   InvalidTransition when Step 5 is closed, drafts are on hold or nothing can be made.
    Security: OWASP A04 - never a second live draft for the same bank line.
    Scope:    BRD S5-A02, S5-A03; default Q-S5-A02-1
    """
    # Step 5 only.
    steps.must_be_open(trade, 5)
    # Drafts on hold are remade, not doubled.
    if live_of(trade).filter(status=Status.ON_HOLD).exists():
        # Plain sentence.
        refuse("Some LC drafts are on hold. Make them again instead.", code="LC_ON_HOLD")
    # Make them.
    return create_drafts(trade)


def reopened(trade, user) -> None:
    """Purpose:  Hook: an earlier step was reopened, so live drafts not yet issued go on hold.
    Inputs:   trade; user - who reopened.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the hold is written to the trade's history.
    Scope:    defaults Q-S5-A03-1, Q-S5-A04-3, Q-S4-A07-1; nothing happens when there are no drafts
    """
    # Issued LCs stay issued; everything else waits.
    count = (
        live_of(trade)
        .exclude(status__in=(Status.ISSUED, Status.ON_HOLD))
        .update(status=Status.ON_HOLD, hold_reason=HOLD_REASON)
    )
    # Only when something changed.
    if count:
        # History row.
        record_action(user, "LC_DRAFTS_ON_HOLD", trade, f"{count} LC drafts put on hold")


def ready(trade) -> list[str]:
    """Purpose:  Reasons Step 5 cannot be completed yet.
    Inputs:   trade - the trade.
    Output:   reasons; empty when every live LC is issued.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A09; default Q13
    """
    # Live drafts and how many are issued.
    states = list(live_of(trade).values_list("status", flat=True))
    # No draft yet.
    if not states:
        # Plain reason.
        return ["No LC draft has been made for this trade yet."]
    # Issued count.
    issued = states.count(Status.ISSUED)
    # How many are left.
    waiting = [f"Every LC must be issued first: {issued} of {len(states)} issued."]
    # Then the banks that still have no draft.
    return ([] if issued == len(states) else waiting) + no_draft(trade)


def no_draft(trade) -> list[str]:
    """Purpose:  Name the banks of the approved allocation that still have no LC draft.
    Inputs:   trade - the trade.
    Output:   one sentence, or an empty list.
    Errors:   none.
    Security: OWASP A04 - a bank skipped for its templates, or whose draft was cancelled, is not lost when
              the other LCs are issued.
    Scope:    BRD S5-A03, S5-A09; defaults Q-S5-A02-1, Q-S5-A04-1
    """
    # Lines that have a live draft.
    taken = live_of(trade).filter(allocation__isnull=False).values("allocation_id")
    # Banks of the others.
    names = [line_name(line) for line in approved_lines(trade).exclude(pk__in=taken)]
    # One sentence for all.
    return [f"These banks have no LC draft yet: {', '.join(names)}."] if names else []
