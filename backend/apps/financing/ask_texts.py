"""Module: financing / the texts for a quote request to a bank.
The screen puts them together, and finance sees and can change the email before it goes out.
Scope: decisions D35, D43; BRD S4-A03
"""

from apps.core.values import iso_day
from apps.financing.goahead import quote_of
from apps.financing.mail import setup_gap
from apps.financing.request import line_rows
from apps.masters.models import AppSetting, Bank
from apps.masters.rfq_templates import SHARED, filled_keys, template_for
from apps.plan.lines import is_cad, is_locked, missing_of
from apps.plan.models import LCLine
from apps.trades.models import Trade


def can_be_asked(line: LCLine) -> bool:
    """Purpose:  Say whether a bank can be asked for a line.
    Inputs:   line.
    Output:   True for a complete line that needs an LC and has no go-ahead.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # What stops it.
    closed = (is_locked(line), is_cad(line), missing_of(line), getattr(quote_of(line), "go_ahead_at", None))
    # Nothing does.
    return not any(closed)


def line_texts(lines: list[LCLine]) -> dict[str, str]:
    """Purpose:  The text of each line that a bank can be asked for.
    Inputs:   lines - of a trade.
    Output:   text by line id, see can_be_asked.
    Errors:   none.
    Security: none.
    Scope:    decisions D35, D41, D43
    """
    # Their labelled values.
    return {str(line.pk): "\n".join(line_rows(line)) for line in filter(can_be_asked, lines)}


def fill(text: str, trade: Trade, bank: Bank) -> str:
    """Purpose:  Fill the fields of a template that do not depend on the chosen lines.
    Inputs:   text; trade; bank.
    Output:   the text; {lines} and {parts} stay for the screen.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Values of the trade and the bank.
    values = {
        "{contract_ref}": str(trade),
        "{bank}": bank.name,
        "{supplier}": str(trade.supplier or trade.seller_name),
        "{commodity}": trade.commodity,
        "{shipment_to}": iso_day(trade.shipment_to) or "",
    }
    # Each field.
    for name, value in values.items():
        # Everywhere in the text.
        text = text.replace(name, value)
    # Filled.
    return text


def bank_views(trade: Trade) -> list[dict]:
    """Purpose:  The email for each bank, for the screen.
    Inputs:   trade.
    Output:   [{"bank", "to", "subject", "body", "problem"}] for the active banks of the Bank Master.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Written texts, read once.
    filled = filled_keys()
    # Their values.
    texts = dict(AppSetting.objects.filter(key__in=filled).values_list("key", "value"))
    # Each bank.
    return [
        bank_view(trade, bank, template_for(bank, filled) or SHARED, texts)
        for bank in Bank.objects.filter(is_active=True)
    ]


def bank_view(trade: Trade, bank: Bank, template: str, texts: dict[str, str]) -> dict:
    """Purpose:  The email to one bank.
    Inputs:   trade; bank; template - id of its text; texts - value by setting key.
    Output:   one entry of bankAsks.banks.
    Errors:   none.
    Security: none.
    Scope:    decision D35
    """
    # Subject and body of its template.
    subject, body = (
        fill(texts.get(f"{template}_{part}_template", ""), trade, bank) for part in ("subject", "body")
    )
    # For the screen.
    return {
        "bank": str(bank.pk),
        "to": bank.rfq_email or None,
        "subject": " ".join(subject.split()),
        "body": body,
        "problem": setup_gap(bank) or None,
    }
