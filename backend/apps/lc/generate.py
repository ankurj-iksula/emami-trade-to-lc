"""Module: lc / generating a pack's documents.
Command generatePack fills every active Word template of the draft's issuing bank with the draft's
values (one set of values for every document), makes a PDF copy when the converter is configured,
and stores the files. Another bank's templates are never used. Old files are kept.
Scope: BRD S5-W08, S5-W13..S5-W16, S5-D01..S5-D09, S5-A05, S5-A06; defaults Q-S5-A04-1,
       Q-S5-A05-1, Q-S5-M05-1, Q-S5-X03-1
"""

import re

from django.utils import timezone

from apps.core.engines.commands import refuse
from apps.core.engines.documents import fill_docx, to_pdf
from apps.core.errors import AppError, ValidationFailed
from apps.core.providers import file_store
from apps.lc import checks, fields
from apps.lc.models import LCDocument
from apps.lc.packs import Status, open_pack, require_state
from apps.lc.sources import live_values
from apps.masters.banktemplates import template_parts
from apps.trades.values import single_date

# Characters kept in a generated file name.
UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
# A value that is one ISO date and nothing else.
ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def on_paper(value):
    """Purpose:  A value as it is printed in a bank document: dates as "21 Feb 2027", like the screens.
    Inputs:   value - a placeholder value (text or a list).
    Output:   the date in words for an ISO date, else the value unchanged.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W15 (the documents show what the user approved on screen)
    """
    # Anything but one ISO date stays as it is.
    if not isinstance(value, str) or not ISO_DAY.fullmatch(value):
        # Unchanged.
        return value
    # A date, or a number that only looks like one.
    day = single_date(value)
    # Day, short month, year.
    return f"{day:%d %b %Y}" if day else value


def read_template(template) -> bytes:
    """Purpose:  Read a bank template's Word file as the Bank Master stored it.
    Inputs:   template - the BankTemplate row.
    Output:   the .docx bytes.
    Errors:   ValidationFailed when the file is missing or unreadable.
    Security: none; the admin upload form already checked the type and size.
    Scope:    BRD S5-W07, S5-D09
    """
    # The uploaded file.
    try:
        # The bytes, wherever the Bank Master stored them; templates are at most 5 MB.
        return template_parts(template)[2]
    except (AppError, OSError, ValueError):  # failure path
        # Plain message naming the template.
        raise ValidationFailed(
            code="TEMPLATE_MISSING",
            message=f"The template {template.document_name} could not be read. Check it in admin.",
        ) from None


def file_base(app, template) -> str:
    """Purpose:  The file name of one generated document, without its extension.
    Inputs:   app - the draft; template - the bank template.
    Output:   for example "SC-123_Bank_A_01_LC_application_form".
    Errors:   none.
    Security: OWASP A03 - only safe characters, so the name is safe in headers and paths.
    Scope:    BRD S5-W16
    """
    # Contract number, bank, order and document.
    parts = (app.trade.contract_reference or str(app.trade_id), app.bank.name, f"{template.sequence:02d}")
    # Then the document name.
    raw = "_".join((*parts, template.document_name))
    # Safe characters only.
    return UNSAFE.sub("_", raw).strip("_")[:150]


def save_file(app, template, name: str, content: bytes) -> None:
    """Purpose:  Store one generated file and record it on the pack.
    Inputs:   app - the draft; template - its template; name - file name with extension; content - bytes.
    Output:   none.
    Errors:   none of its own.
    Security: files only through the file store; the path stays on the server.
    Scope:    BRD S5-W16
    """
    # Store it.
    path = file_store().save(f"lc_packs/{app.trade_id}", name, content)
    # Format from the extension.
    file_format = LCDocument.Format.PDF if name.endswith(".pdf") else LCDocument.Format.WORD
    # Record it.
    LCDocument.objects.create(
        application=app, template=template, file_format=file_format, filename=name, path=path
    )


def store_template(app, template, values: dict) -> int:
    """Purpose:  Fill one template and store its Word file and, when configured, its PDF copy.
    Inputs:   app - the draft; template - the bank template; values - placeholder values.
    Output:   the number of files stored.
    Errors:   ValidationFailed for a bad template; UpstreamFailed when the converter fails.
    Security: the template renders in the documents engine's sandbox.
    Scope:    BRD S5-A05, S5-A06; default Q-S5-M05-1 (Word and PDF)
    """
    # Filled Word file.
    filled = fill_docx(read_template(template), values)
    # Name of this document.
    base = file_base(app, template)
    # Word file.
    save_file(app, template, f"{base}.docx", filled)
    # PDF copy when a converter is configured.
    pdf = to_pdf(filled, f"{base}.docx")
    # Store it too.
    if pdf:
        # Same name, PDF.
        save_file(app, template, f"{base}.pdf", pdf)
    # Count.
    return 2 if pdf else 1


def build(app, user) -> int:
    """Purpose:  Generate every document of the bank's set for one draft.
    Inputs:   app - the draft; user - who generates (the preparer).
    Output:   the number of files stored.
    Errors:   as store_template.
    Security: OWASP A09 - the preparer is recorded, so a different user approves (Q10).
    Scope:    BRD S5-W08, S5-A06, S5-W15 (one set of values for every document)
    """
    # Source values, and the values after the user's changes.
    values = live_values(app)
    # Bank's active templates in pack order.
    templates = list(app.bank.templates.filter(is_active=True).order_by("sequence", "pk"))
    # Placeholders: fields, enclosures for the covering letter and the date.
    given = fields.final_of(app, values) | {
        "enclosures": [template.document_name for template in templates],
        "today": timezone.localdate().isoformat(),
    }
    # Dates as the screens show them.
    filled = {key: on_paper(value) for key, value in given.items()}
    # Files made from here on are the current ones.
    app.generated_at, app.generated_by, app.values = timezone.now(), user, values
    # Every template.
    count = sum(store_template(app, template, filled) for template in templates)
    # Save the generation.
    app.save(update_fields=["generated_at", "generated_by", "values", "updated_at"])
    # Count.
    return count


def generate_pack(trade, body: dict, user) -> str:
    """Purpose:  Command generatePack: build the bank's document set for one draft.
    Inputs:   trade; body {"bank"}; user - who generates.
    Output:   the audit sentence.
    Errors:   InvalidTransition when the pack is not a draft or the bank has no templates.
    Security: OWASP A04 - generation is checked on the server.
    Scope:    BRD S5-A05, S5-A06; default Q-S5-A04-1
    """
    # The draft.
    app = open_pack(trade, body)
    # Drafts only.
    require_state(app, {Status.DRAFT}, "Only a draft pack can be generated.")
    # Contract and bank blocks.
    blocks = checks.contract_blocks(trade) + [text for text in (checks.template_block(app.bank),) if text]
    # Nothing is generated while one applies.
    if blocks:
        # All reasons.
        refuse(" ".join(blocks), code="PACK_BLOCKED")
    # Audit sentence.
    return f"Generated {build(app, user)} files for the LC pack for {app.bank}"
