"""Module: masters / bank document templates API.
Adds or replaces a Word template in a bank's LC document set, and takes one out of the set. A
replaced or removed template is switched off and kept, never deleted (Q-S5-A05-1). Template files
open at GET /api/files/tpl-<id>.
Scope: SOW step 5 (bank-specific templates, 10 to 12 per bank, P-M04)
"""

from django.db import transaction
from django.db.models import Max
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404, read_upload
from apps.core.audit import record_action
from apps.core.errors import AccessDenied, NotFound, ValidationFailed
from apps.core.providers import file_store
from apps.core.roles import Area, can_view
from apps.core.views import is_admin, require_admin
from apps.masters.admin import TEMPLATE_MAX_BYTES
from apps.masters.models import TEMPLATE_KIND_CHOICES, Bank, BankTemplate
from apps.masters.shapes import bank_view

# Template kinds of the screen (frontend TemplateKind).
TEMPLATE_KINDS = frozenset(value for value, _label in TEMPLATE_KIND_CHOICES)
# Start of every .docx file (a zip archive).
DOCX_MAGIC = b"PK\x03\x04"
# Longest template name.
NAME_MAX = 120
# Word file type.
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def word_file(request: Request) -> dict:
    """Purpose:  Read and check an uploaded Word template.
    Inputs:   request - multipart request with a "file" part.
    Output:   {"name", "content_type", "content"}.
    Errors:   ValidationFailed for a missing, too large or non-Word file.
    Security: OWASP A04 - shared upload checks, then .docx name and zip signature, 5 MB limit.
    Scope:    SOW step 5
    """
    # Shared checks (present, size, readable type), then the Word checks.
    return checked_word(read_upload(request))


def checked_word(upload: dict) -> dict:
    """Purpose:  Check that a file is a Word file of the allowed size.
    Inputs:   upload - {"name", "content_type", "content"}.
    Output:   the same file.
    Errors:   ValidationFailed for another type or a file over 5 MB.
    Security: OWASP A04 - .docx name and zip signature, size limit.
    Scope:    SOW step 5
    """
    # Word files only, by name and by content.
    if not upload["name"].lower().endswith(".docx") or not upload["content"].startswith(DOCX_MAGIC):
        # Plain message.
        raise ValidationFailed(code="TEMPLATE_TYPE", message="Upload a Word file (.docx).")
    # Template size limit.
    if len(upload["content"]) > TEMPLATE_MAX_BYTES:
        # Plain message.
        raise ValidationFailed(code="TEMPLATE_SIZE", message="The template must be 5 MB or smaller.")
    # Checked file.
    return upload


def template_fields(data) -> tuple[str, str]:
    """Purpose:  Check the kind and name of a new template.
    Inputs:   data - form values.
    Output:   (kind, name).
    Errors:   ValidationFailed for an unknown kind or a missing or long name.
    Security: OWASP A03 - fixed kinds; name size limited.
    Scope:    SOW step 5
    """
    # Values as text.
    kind, name = str(data.get("kind", "")), str(data.get("name", "")).strip()
    # Known kind and a name of 1 to 120 characters.
    if kind not in TEMPLATE_KINDS or not 0 < len(name) <= NAME_MAX:
        # Plain message.
        raise ValidationFailed(code="TEMPLATE_FIELDS", message="Choose the document kind and enter its name.")
    # Checked values.
    return kind, name


def bank_template(bank: Bank, template_id) -> BankTemplate:
    """Purpose:  Load one active template of a bank.
    Inputs:   bank - the bank; template_id - template id from the path or form.
    Output:   the template.
    Errors:   NotFound when it is not an active template of this bank.
    Security: OWASP A01 - a template of another bank is never touched.
    Scope:    SOW step 5
    """
    # Digits only.
    number = str(template_id)
    # Active template of this bank.
    row = bank.templates.filter(pk=int(number), is_active=True).first() if number.isdigit() else None
    # Missing.
    if row is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Found.
    return row


def bank_answer(bank: Bank) -> Response:
    """Purpose:  The bank in the Bank shape, freshly loaded with its templates.
    Inputs:   bank - the bank.
    Output:   the response.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5
    """
    # Fresh row with templates.
    return Response(bank_view(Bank.objects.prefetch_related("templates").get(pk=bank.pk)))


@api_view(["POST"])
def add_template(request: Request, pk: int) -> Response:
    """Purpose:  Add a Word template to a bank's document set, or replace one (the old one is kept).
    Inputs:   request - multipart {file, kind, name, replaces?}; pk - bank id.
    Output:   the Bank dict.
    Errors:   AccessDenied, NotFound, ValidationFailed.
    Security: OWASP A01 admin only; A04 Word files only, stored by hash path; A09 audited.
    Scope:    contract uploadBankTemplate -> POST /api/masters/banks/{id}/templates
    """
    # Admin only.
    require_admin(request.user)
    # Bank, form values, replaced template and file, all checked.
    bank = get_or_404(Bank.objects.all(), pk)
    # Kind and name.
    kind, name = template_fields(request.data)
    # Template being replaced, if any.
    old = bank_template(bank, request.data["replaces"]) if request.data.get("replaces") else None
    # Stored with its checked file.
    keep_template(bank, (kind, name, old), word_file(request), request.user)
    # Bank.
    return bank_answer(bank)


def keep_template(bank: Bank, entry: tuple, upload: dict, user) -> BankTemplate:
    """Purpose:  Store a checked Word template in a bank's set; a replaced one is switched off and kept.
    Inputs:   bank - the bank; entry - (kind, name, template being replaced or None); upload - checked
              file; user - who saves, or None for the server command.
    Output:   the new template.
    Errors:   UpstreamFailed when storage fails.
    Security: OWASP A04 stored by hash path; A09 audited.
    Scope:    contract uploadBankTemplate
    """
    # Kind, name and the replaced template.
    kind, name, old = entry
    # Store, switch off the old one, add the new one and audit together.
    with transaction.atomic():
        # Position: the replaced one's, else after the last.
        sequence = old.sequence if old else (bank.templates.aggregate(top=Max("sequence"))["top"] or 0) + 1
        # The old template stays, switched off.
        BankTemplate.objects.filter(pk=getattr(old, "pk", None)).update(is_active=False)
        # New row with the stored file.
        row = BankTemplate.objects.create(
            bank=bank, document_name=name, kind=kind, sequence=sequence, file_name=upload["name"][:255],
            blob_path=file_store().save("bank_templates", upload["name"], upload["content"]),
        )  # fmt: skip
        # Audit row.
        record_action(
            user, "BANK_TEMPLATE_ADDED", row, f"{bank}: {name}" + (" (replaces an older file)" if old else "")
        )
    # New template.
    return row


@api_view(["DELETE"])
def remove_template(request: Request, pk: int, template_id: int) -> Response:
    """Purpose:  Take one template out of a bank's document set. It is switched off and kept.
    Inputs:   request - DELETE; pk - bank id; template_id - template id.
    Output:   the Bank dict.
    Errors:   AccessDenied, NotFound.
    Security: OWASP A01 admin only; A09 audited; keep data rather than delete.
    Scope:    contract removeBankTemplate -> DELETE /api/masters/banks/{id}/templates/{template}
    """
    # Admin only.
    require_admin(request.user)
    # Bank and its active template.
    bank = get_or_404(Bank.objects.all(), pk)
    # Template.
    row = bank_template(bank, template_id)
    # Switch off and audit together.
    with transaction.atomic():
        # Kept, switched off.
        row.is_active = False
        # Save.
        row.save(update_fields=["is_active"])
        # Audit row.
        record_action(request.user, "BANK_TEMPLATE_REMOVED", row, f"{bank}: {row.document_name}")
    # Bank.
    return bank_answer(bank)


def template_resolver(pk: int, user) -> tuple[str, str, bytes]:
    """Purpose:  Resolve "tpl-<pk>" for GET /api/files/{id}: a bank template file.
    Inputs:   pk - template id; user - the request user.
    Output:   (file name, Word type, bytes).
    Errors:   AccessDenied for users who are neither admins, masters viewers nor LC viewers; NotFound.
    Security: OWASP A01; the storage path never leaves the server.
    Scope:    SOW step 5
    """
    # Admins, masters viewers (Audit) and the LC team.
    if not (is_admin(user) or can_view(user, Area.MASTERS) or can_view(user, Area.LC)):
        # Refuse.
        raise AccessDenied(code="FILE_VIEW_DENIED", message="You do not have access to view this.")
    # Template row.
    row = get_or_404(BankTemplate.objects.all(), pk)
    # File parts.
    return template_parts(row)


def template_parts(row: BankTemplate) -> tuple[str, str, bytes]:
    """Purpose:  The name, type and bytes of a template file, wherever it is stored.
    Inputs:   row - the template.
    Output:   (file name, Word type, bytes).
    Errors:   UpstreamFailed when storage fails.
    Security: the storage path never leaves the server.
    Scope:    SOW step 5
    """
    # Stored through the file store (screen uploads).
    if row.blob_path:
        # From the file store.
        return row.file_name, DOCX_TYPE, file_store().read(row.blob_path)
    # Uploaded on the admin page.
    return row.template_file.name.rsplit("/", 1)[-1], DOCX_TYPE, row.template_file.read()
