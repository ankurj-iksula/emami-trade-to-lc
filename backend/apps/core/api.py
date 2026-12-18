"""Module: core / shared API pieces.
Maps typed errors to HTTP answers, checks uploads, and gives every API view the same access helpers.
Scope: infra
"""

import logging

from django.conf import settings
from django.http import Http404
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.errors import AppError, NotFound, ValidationFailed
from apps.extraction.readers import kind_of_file

# Files that run on a computer: never kept. Any other file may be kept unread, for example an old Word
# Q88 or a ZIP (Q-S3-A02-2).
PROGRAMS = (
    *(".exe", ".com", ".scr", ".msi", ".msp", ".dll", ".sys", ".cpl", ".pif", ".bat", ".cmd", ".ps1"),
    *(".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".lnk", ".reg", ".jar", ".sh", ".app"),
    *(".apk", ".dmg", ".iso", ".img", ".vhd", ".html", ".htm", ".svg"),
)
# Structured API log.
log = logging.getLogger("trade_lc.api")


def handle_error(error, context):
    """Purpose:  Turn typed errors into one JSON shape: {"detail", "code"} (frontend API_CONTRACT rule 4).
    Inputs:   error - the raised exception; context - DRF view context.
    Output:   the HTTP response, or None to let Django show a server error.
    Errors:   none.
    Security: OWASP A10 - safe message only; internal detail goes to the log, never the browser.
    Scope:    infra
    """
    # Typed errors from the services.
    if isinstance(error, AppError):
        # One log line with the code only.
        log.info("request_refused", extra={"event": "request_refused", "code": error.code})
        # Stable shape for the screens.
        return Response({"detail": error.message, "code": error.code}, status=error.http_status)
    # Django's own 404 takes the same shape.
    if isinstance(error, Http404):
        # Same message as NotFound.
        return Response({"detail": "The record was not found.", "code": "NOT_FOUND"}, status=404)
    # DRF errors (validation, sign-in) keep DRF's handling.
    return exception_handler(error, context)


def get_or_404(queryset, pk):
    """Purpose:  Load one record or raise the typed NotFound.
    Inputs:   queryset - records the user may see; pk - record id.
    Output:   the record.
    Errors:   NotFound when it does not exist in the queryset.
    Security: OWASP A01 - the same answer for missing and hidden records.
    Scope:    infra
    """
    # One query.
    record = queryset.filter(pk=pk).first()
    # Missing or hidden.
    if record is None:
        # Typed error.
        raise NotFound(code="NOT_FOUND", message="The record was not found.")
    # Found.
    return record


def read_upload(request, keep_unread: bool = False) -> dict:
    """Purpose:  Check and read the file a user uploaded.
    Inputs:   request - request with a "file" part; keep_unread - documents the system cannot read
              are kept too, and the user types the fields.
    Output:   {"name", "content_type", "content"}.
    Errors:   ValidationFailed when the file is missing, too large or of an unsupported type.
    Security: OWASP A04 unrestricted upload - type and size are checked before anything is stored.
    Scope:    SOW step 2 (manual upload)
    """
    # The uploaded file.
    upload = request.FILES.get("file")
    # A file is required.
    if upload is None:
        # Refuse.
        raise ValidationFailed(code="UPLOAD_MISSING", message="Choose a file to upload.")
    # Declared type, empty when the browser sent none.
    content_type = upload.content_type or ""
    # Size and type rules.
    check_upload(upload.name, content_type, upload.size, keep_unread)
    # File parts.
    return {"name": upload.name, "content_type": content_type, "content": upload.read()}


def check_upload(name: str, content_type: str, size_bytes: int, keep_unread: bool = False) -> None:
    """Purpose:  Refuse an upload that is too large or not a document type.
    Inputs:   name - file name; content_type - declared type; size_bytes - file size;
              keep_unread - any other file is kept too, except a program.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A04 unrestricted upload - never a program; a stored file is never run or opened as a
              page, it is only sent back as a download.
    Scope:    SOW step 2 (manual upload); default Q-S3-A02-2
    """
    # Size limit.
    if size_bytes > settings.MAX_UPLOAD_BYTES:
        # Refuse.
        raise ValidationFailed(code="UPLOAD_TOO_LARGE", message="The file must be 20 MB or smaller.")
    # Documents kept without reading.
    if keep_unread and not name.lower().endswith(PROGRAMS):
        # Fine.
        return
    # Readable types only.
    if kind_of_file(name, content_type) == "other":
        # Refuse.
        raise ValidationFailed(code="UPLOAD_TYPE", message="Upload a PDF, Word or image file.")
