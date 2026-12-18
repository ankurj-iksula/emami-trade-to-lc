"""Module: financing / asking finance for the funding quote.
The request goes by itself, to finance only, as soon as trade, vessel, LC bank and quantity are known.
Scope: decision D34
"""

from operator import itemgetter

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.values import iso_minute
from apps.financing.models import QuoteRequest
from apps.lc.sources import contract_values
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.masters.models import setting
from apps.plan.fields import payment_text, vessel_name
from apps.plan.lines import State, lines_of, live_lines, state_of, supplier_of
from apps.plan.models import LCLine
from apps.plan.money import value_of
from apps.plan.totals import mt
from apps.trades.models import Trade

# Settings: address of finance, and the wording of the request.
ADDRESS, SUBJECT, BODY = "finance_email", "quote_request_subject_template", "quote_request_body_template"
# Shown while there is no address.
NO_ADDRESS = "Enter the email address of finance in the company settings."
# Setting: the system asks the banks, unless it is "no".
ASK_BANKS = "ask_banks"
# What finance fills in, for each line.
TO_FILL = (
    "Confirmation (bank and rate):",
    "Interim funding (bank and rate):",
    "RA funding (bank and rate):",
    "Valid until:",
)


def shipment_of(trade: Trade) -> str:
    """Purpose:  The shipment period of a trade as text.
    Inputs:   trade - the trade.
    Output:   "from to to", or the text of the contract.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Both days, when they are known.
    if trade.shipment_from and trade.shipment_to:
        # As on the screens.
        return f"{trade.shipment_from:%d %b %Y} to {trade.shipment_to:%d %b %Y}"
    # As written.
    return contract_values(trade).get("latestShipment", "")


def line_rows(line: LCLine) -> list[str]:
    """Purpose:  The labelled values of one line in a request.
    Inputs:   line - complete.
    Output:   one text line for each value, without a value that is not known.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43 (the labels of Emami's own request)
    """
    # Trade and supplier.
    trade, supplier = line.trade, supplier_of(line)
    # Label and value.
    values = (
        ("LC line", str(line)),
        ("LC opening bank", str(line.bank)),
        ("Amount up to", f"{line.currency} {value_of(line):,.2f}"),
        ("Quantity", f"{mt(line.quantity_mt)} MT"),
        ("Supplier", getattr(supplier, "name", "") or trade.seller_name),
        ("Supplier country", getattr(supplier, "country", "")),
        ("Payment", payment_text(line)),
        ("Commodity", trade.commodity or line.commodity_text),
        ("Origin", trade.origin),
        ("Vessel", vessel_name(line)),
        ("Shipment period", shipment_of(trade)),
        ("LC date", f"{line.lc_date:%d %b %Y}" if line.lc_date else ""),
    )
    # As text, without the empty ones.
    return [": ".join(pair) for pair in filter(itemgetter(1), values)]


def line_text(line: LCLine) -> str:
    """Purpose:  The block of one line in the request to finance.
    Inputs:   line - complete.
    Output:   its values and the empty lines finance fills in.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Values first.
    return "\n".join([*line_rows(line), *TO_FILL])


def text_of(trade: Trade, lines: list[LCLine]) -> tuple[str, str]:
    """Purpose:  Subject and body of the request.
    Inputs:   trade - the trade; lines - the lines to ask for.
    Output:   (subject, body).
    Errors:   none.
    Security: only the known placeholders are replaced; no template language runs.
    Scope:    decision D34
    """
    # Values of the placeholders.
    values = {
        "{contract}": str(trade),
        "{supplier}": str(trade.supplier or trade.seller_name),
        "{lines}": "\n\n".join(map(line_text, lines)),
    }
    # Both texts of the admin.
    texts = [setting(SUBJECT), setting(BODY)]
    # Each placeholder.
    for name, value in values.items():
        # In both.
        texts = [text.replace(name, value) for text in texts]
    # One line only for the subject.
    return " ".join(texts[0].split()), texts[1]


def to_finance(trade: Trade, purpose: str, text: tuple[str, str], user) -> OutboundEmail:
    """Purpose:  Queue an email to finance.
    Inputs:   trade - the trade; purpose - of the email; text - (subject, body); user - who, or None.
    Output:   the queued email.
    Errors:   InvalidTransition while there is no address.
    Security: goes only to the address in the settings, which must be in the company's domain.
    Scope:    decision D34
    """
    # One address or more.
    address = setting(ADDRESS)
    # Not set up.
    if not address:
        # Plain message.
        refuse(NO_ADDRESS, code="FINANCE_EMAIL_MISSING")
    # Queued; the send job runs after the transaction.
    return outbound.queue(outbound.Draft(purpose, outbound.addresses(address), *text, trade=trade), user)


def claim(lines: list[LCLine]) -> list[LCLine]:
    """Purpose:  Mark lines as asked for, unless someone else did so at the same moment.
    Inputs:   lines - not asked for yet.
    Output:   the lines this call marked.
    Errors:   none.
    Security: OWASP A04 - the database decides, so finance never gets the same request twice.
    Scope:    decision D34
    """
    # Time of the request.
    now = timezone.now()
    # One by one.
    return [
        line
        for line in lines
        if LCLine.objects.filter(pk=line.pk, quote_asked_at__isnull=True).update(quote_asked_at=now)
    ]


def ask(trade: Trade, lines: list[LCLine], user) -> QuoteRequest:
    """Purpose:  Send the request for some lines of a trade.
    Inputs:   trade; lines - complete lines; user - who asks, or None.
    Output:   the request.
    Errors:   InvalidTransition without the address of finance.
    Security: none.
    Scope:    decision D34; BRD S4-W03
    """
    # The email.
    email = to_finance(trade, OutboundEmail.Purpose.QUOTE_ASK, text_of(trade, lines), user)
    # Stored with its lines.
    request = QuoteRequest.objects.create(trade=trade, email=email, line_ids=[line.pk for line in lines])
    # When it was asked.
    LCLine.objects.filter(pk__in=request.line_ids).update(quote_asked_at=timezone.now())
    # History.
    record_action(
        user, "QUOTE_REQUESTED", trade, f"Asked finance for the quote of {', '.join(map(str, lines))}"
    )
    # The request.
    return request


def without_quote(lines) -> list[LCLine]:
    """Purpose:  The lines that are complete and wait for their quote.
    Inputs:   lines - LC lines.
    Output:   those lines.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # By state.
    return [line for line in lines if state_of(line) == State.QUOTE]


def by_trade(lines: list[LCLine]) -> dict[Trade, list[LCLine]]:
    """Purpose:  Group lines by their trade.
    Inputs:   lines - linked LC lines.
    Output:   trade to its lines.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Trade to lines.
    groups: dict[Trade, list[LCLine]] = {}
    # Line by line.
    for line in lines:
        # With the others of its trade.
        groups.setdefault(line.trade, []).append(line)
    # All groups.
    return groups


def ask_due(user) -> None:
    """Purpose:  Hook: ask finance for every line that has become complete.
    Inputs:   user - who acts, or None.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D35 (only while the system does not ask the banks)
    """
    # Finance asks the banks in the system, or its address is not known.
    if setting(ASK_BANKS) != "no" or not setting(ADDRESS):
        # Nothing is sent.
        return
    # Lines nobody was asked for.
    due = live_lines().filter(trade__isnull=False, quote_asked_at__isnull=True, given_on__isnull=True)
    # One email for each trade.
    for trade, lines in by_trade(claim(without_quote(due))).items():
        # Sent.
        ask(trade, lines, user)


def send_request(trade: Trade, _body: dict, user) -> str:
    """Purpose:  Command sendQuoteRequest: ask finance again for the lines without a quote.
    Inputs:   trade; _body - not used; user - of finance.
    Output:   sentence for the history.
    Errors:   InvalidTransition ASK_BANKS_ON while the system asks the banks, or when no line waits.
    Security: none.
    Scope:    decisions D34, D35; BRD S4-A03
    """
    # The system asks the banks.
    if setting(ASK_BANKS) != "no":
        # Plain message.
        refuse("The system asks the banks. Send the request to a bank instead.", code="ASK_BANKS_ON")
    # Lines that wait.
    lines = without_quote(lines_of(trade))
    # None.
    if not lines:
        # Plain message.
        refuse("No LC line of this trade waits for a funding quote.", code="QUOTE_REQUEST_EMPTY")
    # Sent.
    ask(trade, lines, user)
    # For the history.
    return f"Asked finance again for the quote of {', '.join(map(str, lines))}"


def ask_go_ahead(trade: Trade, _body: dict, user) -> str:
    """Purpose:  Command askGoAhead: ask finance by email to give the go-ahead.
    Inputs:   trade - the trade; _body - unused; user - who.
    Output:   audit sentence.
    Errors:   InvalidTransition when no line waits for it, or while there is no address.
    Security: goes to finance only, and shows no rate.
    Scope:    decision D34
    """
    # Lines with a quote and without the go-ahead.
    names = ", ".join(str(line) for line in lines_of(trade) if state_of(line) == State.GO_AHEAD)
    # None waits.
    if not names:
        # Plain message.
        refuse("No LC line of this trade waits for the go-ahead.", code="GO_AHEAD_EMPTY")
    # Short text.
    text = (
        f"Go-ahead needed: {trade}",
        f"Please check the funding quote of {names} (contract {trade}) in Trade to LC and give the go-ahead.",
    )
    # Queued.
    to_finance(trade, OutboundEmail.Purpose.GO_AHEAD, text, user)
    # For the trade's history.
    return f"Asked finance for the go-ahead of {names}"


def note_thread(email: OutboundEmail, conversation: str) -> None:
    """Purpose:  Hook: keep the email thread of a sent request, to match the answer.
    Inputs:   email - the sent email; conversation - its thread id.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # The request of this email.
    QuoteRequest.objects.filter(email=email).update(conversation_id=conversation[:255])


def sent_view(request: QuoteRequest) -> dict:
    """Purpose:  A request that was made, for the screen.
    Inputs:   request - the request with its email.
    Output:   address, texts, lines, time and the reason when it could not be sent.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Its email.
    email = request.email
    # As queued.
    return {
        "to": email.to_addresses,
        "subject": email.subject,
        "body": email.body_text,
        "lines": [str(pk) for pk in request.line_ids],
        "sentAt": iso_minute(email.sent_at),
        "problem": email.failure_reason or None,
    }


def next_view(trade: Trade, waiting: list[LCLine]) -> dict:
    """Purpose:  The request that goes out next, for the screen.
    Inputs:   trade; waiting - its lines without a quote.
    Output:   the same keys as sent_view; problem says when the address of finance is missing.
    Errors:   none.
    Security: none.
    Scope:    decision D34
    """
    # Address and texts.
    address, (subject, body) = setting(ADDRESS), text_of(trade, waiting)
    # Not sent yet.
    return {
        "to": address or None,
        "subject": subject,
        "body": body,
        "lines": [str(line.pk) for line in waiting],
        "sentAt": None,
        "problem": None if address else NO_ADDRESS,
    }


def is_covered(request: QuoteRequest | None, waiting: list[LCLine]) -> bool:
    """Purpose:  Say whether the last request covers every line that waits.
    Inputs:   request - or None; waiting - lines without a quote.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D43
    """
    # Sent, and no new line since.
    return request is not None and all(line.quote_asked_at for line in waiting)


def request_view(trade: Trade, lines: list[LCLine]) -> dict | None:
    """Purpose:  The request of a trade for the screen: the last one sent, or the next one.
    Inputs:   trade; lines - of the trade.
    Output:   the shape of quoteRequest; None while the system asks the banks, or when nothing waits.
    Errors:   none.
    Security: none.
    Scope:    decisions D34, D35
    """
    # The system asks the banks.
    if setting(ASK_BANKS) != "no":
        # Not shown.
        return None
    # Lines that wait.
    waiting = without_quote(lines)
    # The last request.
    last = QuoteRequest.objects.filter(trade=trade).select_related("email").first()
    # It covers every waiting line.
    if is_covered(last, waiting):
        # As it was sent.
        return sent_view(last)
    # The next one.
    return next_view(trade, waiting) if waiting else None
