"""Module: core / document generation engine.
Fills a Word template with values (docxtpl) and, when a converter is configured, makes a PDF of it
(Gotenberg). Used by the LC pack and any other generated letter. Knows nothing about LCs.
Scope: SOW step 5 automation lines 5-6 (bank documents in Word/PDF, P-M06), D19
"""

import io
import zipfile

import httpx
from django.conf import settings
from docxtpl import DocxTemplate
from jinja2.sandbox import SandboxedEnvironment

from apps.core.errors import UpstreamFailed, ValidationFailed


def fill_docx(template_bytes: bytes, values: dict) -> bytes:
    """Purpose:  Fill a Word template's {{ placeholders }} with values.
    Inputs:   template_bytes - the .docx template; values - placeholder name to value.
    Output:   the filled .docx bytes.
    Errors:   ValidationFailed when the template cannot be read or filled.
    Security: OWASP A03 - placeholders render in a sandboxed Jinja environment, so a template
              uploaded by an admin cannot run code.
    Scope:    SOW step 5 automation line 5
    """
    try:
        # Template from bytes.
        document = DocxTemplate(io.BytesIO(template_bytes))
        # Sandboxed rendering; missing names render empty.
        document.render(values, jinja_env=SandboxedEnvironment(autoescape=True))
        # Output buffer.
        out = io.BytesIO()
        # Write the filled file.
        document.save(out)
    except Exception as error:  # failure path  # noqa: BLE001 - any template fault is a user-fixable template problem
        # Plain message; the template is the admin's to fix.
        raise ValidationFailed(
            code="TEMPLATE_INVALID", message="A bank template could not be filled. Check it in admin."
        ) from error
    # Filled bytes.
    return out.getvalue()


def placeholders_of(template_bytes: bytes) -> set[str]:
    """Purpose:  The placeholder names a Word template asks for.
    Inputs:   template_bytes - the .docx template.
    Output:   the names, for example {"amount", "fema_purpose_code"}.
    Errors:   ValidationFailed when the template cannot be read.
    Security: OWASP A03 - the template is only parsed, never run.
    Scope:    SOW step 5 automation line 5
    """
    try:
        # Template from bytes.
        document = DocxTemplate(io.BytesIO(template_bytes))
        # Names used in the body, the headers and the footers.
        return document.get_undeclared_template_variables(SandboxedEnvironment(autoescape=True))
    except Exception as error:  # failure path  # noqa: BLE001 - any template fault is a user-fixable template problem
        # Plain message; the template is the admin's to fix.
        raise ValidationFailed(
            code="TEMPLATE_INVALID", message="A bank template could not be read. Check it in admin."
        ) from error


def to_pdf(docx_bytes: bytes, name: str) -> bytes | None:
    """Purpose:  Convert a .docx to PDF through Gotenberg, when it is configured.
    Inputs:   docx_bytes - the Word file; name - file name for the converter.
    Output:   the PDF bytes, or None when no converter is configured.
    Errors:   UpstreamFailed when the converter fails or times out.
    Security: OWASP A10 - a timeout on the outside call.
    Scope:    P-M06 (Word/PDF), D19
    """
    # No converter configured: Word files only.
    if not settings.GOTENBERG_URL:
        # Caller keeps the Word file.
        return None
    try:
        # LibreOffice route of Gotenberg.
        response = httpx.post(
            f"{settings.GOTENBERG_URL}/forms/libreoffice/convert",
            files={"files": (name, docx_bytes)},
            timeout=settings.OUTSIDE_CALL_TIMEOUT_SECONDS,
        )
        # Non-2xx is a failure.
        response.raise_for_status()
    except httpx.HTTPError as error:  # failure path
        # Typed failure for the screen.
        raise UpstreamFailed(
            code="PDF_CONVERT_FAILED", message="The PDF could not be made. Try again."
        ) from error
    # PDF bytes.
    return response.content


def zip_files(files: dict[str, bytes]) -> bytes:
    """Purpose:  Put several generated files into one zip for download or email.
    Inputs:   files - file name to bytes.
    Output:   the zip bytes.
    Errors:   none.
    Security: none; names are made by the application, not typed by users.
    Scope:    SOW step 5 automation line 6 (document set per bank)
    """
    # In-memory zip.
    out = io.BytesIO()
    # Compressed archive.
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        # One entry per file.
        for name, content in files.items():
            # Add it.
            archive.writestr(name, content)
    # Zip bytes.
    return out.getvalue()
