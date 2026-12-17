"""Module: mailbox / inbox API.
Lists the emails read from the shared mailbox, lets the Trade team ask for an immediate check,
and serves stored files to users who may view the step they belong to.
Scope: SOW steps 1-5 (mail intake, document viewer)
"""

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404
from apps.core.errors import AccessDenied
from apps.core.providers import file_store
from apps.core.roles import Area, require_change, require_view, roles_of
from apps.mailbox.models import Attachment, InboundEmail

# Filters the inbox accepts: query parameter -> model field.
INBOX_FILTERS = {"kind": "kind", "status": "status"}
# File types the document viewer may show inline.
VIEWABLE_TYPES = frozenset({"application/pdf", "image/png", "image/jpeg"})


class AttachmentSerializer(serializers.ModelSerializer):
    """One stored file, without its storage path."""

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = Attachment
        # Columns; blob_path is never sent.
        fields = ["id", "filename", "content_type", "size_bytes"]


class InboundEmailSerializer(serializers.ModelSerializer):
    """One inbox row."""

    # Files of the email.
    attachments = AttachmentSerializer(many=True, read_only=True)

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = InboundEmail
        # Columns; the body is sent for the preview pane.
        fields = [
            "id",
            "sender",
            "subject",
            "received_at",
            "kind",
            "kind_confidence",
            "status",
            "failure_reason",
            "body_text",
            "attachments",
        ]


@api_view(["GET"])
def inbox(request: Request) -> Response:
    """Purpose:  List mailbox emails, newest first, with optional kind and status filters.
    Inputs:   request - query parameters kind, status, page.
    Output:   one page of emails.
    Errors:   AccessDenied for users without the Trade Confirmation view right.
    Security: OWASP A01 view check; filters map to fixed fields only (no free query).
    Scope:    SOW steps 1-5
    """
    # Inbox is part of step 1.
    require_view(request.user, Area.TRADE_CONFIRMATION)
    # Known filters only.
    wanted = {
        field: request.query_params[name]
        for name, field in INBOX_FILTERS.items()
        if name in request.query_params
    }
    # Emails with their files in one extra query.
    emails = InboundEmail.objects.filter(**wanted).prefetch_related("attachments")
    # One page.
    paginator = PageNumberPagination()
    # Page of rows.
    page = paginator.paginate_queryset(emails, request)
    # Paged answer.
    return paginator.get_paginated_response(InboundEmailSerializer(page, many=True).data)


@api_view(["POST"])
def poll_now(request: Request) -> Response:
    """Purpose:  Check the mailbox now instead of waiting for the next scheduled run.
    Inputs:   request - signed-in Trade team request.
    Output:   {"new_emails": count}.
    Errors:   AccessDenied; UpstreamFailed when the mailbox cannot be read.
    Security: OWASP A01 change check.
    Scope:    SOW steps 1-5
    """
    # Trade team only.
    require_change(request.user, Area.TRADE_CONFIRMATION)
    # Imported here to keep the jobs module out of URL loading.
    from apps.extraction.jobs import poll_mailbox  # noqa: PLC0415 - avoids import cycle at start-up

    # Run the same job the schedule runs.
    return Response({"new_emails": poll_mailbox()})


@api_view(["GET"])
def attachment_file(request: Request, pk: int) -> HttpResponse:
    """Purpose:  Send one stored file to the document viewer.
    Inputs:   request - signed-in request; pk - attachment id.
    Output:   the file bytes with their type, shown inline.
    Errors:   AccessDenied for users with no role; NotFound.
    Security: OWASP A01 - every role views trade documents (all roles view steps 1-5); the
              storage path is never exposed; nosniff stops the browser guessing the type.
    Scope:    SOW steps 1-5
    """
    # Users with no role see nothing.
    if not roles_of(request.user):
        # Same refusal as the areas.
        raise AccessDenied(code="FILE_VIEW_DENIED", message="You do not have access to view this.")
    # The file row.
    attachment = get_or_404(Attachment.objects.all(), pk)
    # Bytes from storage with their declared type.
    response = HttpResponse(file_store().read(attachment.blob_path), content_type=safe_type(attachment))
    # Show in the viewer under a safely encoded name.
    response["Content-Disposition"] = content_disposition_header(False, attachment.filename)
    # No type guessing.
    response["X-Content-Type-Options"] = "nosniff"
    # File response.
    return response


def safe_type(attachment: Attachment) -> str:
    """Purpose:  Choose the content type to send for a stored file.
    Inputs:   attachment - the file row.
    Output:   the declared type for PDFs and images, a download type for anything else.
    Errors:   none.
    Security: OWASP A03 - a sender cannot make the browser run an HTML or script file inline.
    Scope:    SOW steps 1-5
    """
    # Types the viewer may show inline.
    return (
        attachment.content_type if attachment.content_type in VIEWABLE_TYPES else "application/octet-stream"
    )
