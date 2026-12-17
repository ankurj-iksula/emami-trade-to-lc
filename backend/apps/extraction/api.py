"""Module: extraction / review API.
Shows the extracted fields of a document and takes the user's line decisions and edits.
Scope: SOW steps 1-4 (user reviews the extracted details)
"""

from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404
from apps.core.roles import require_view
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.review import area_of, decide_field, edit_field


class FieldSerializer(serializers.ModelSerializer):
    """One extracted field line."""

    # Value to use downstream.
    final_value = serializers.CharField(read_only=True)

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = ExtractedField
        # Columns.
        fields = [
            "id",
            "key",
            "label",
            "group",
            "extracted_value",
            "edited_value",
            "final_value",
            "confidence",
            "source_hint",
            "review",
        ]


class ExtractionSerializer(serializers.ModelSerializer):
    """One extraction with its lines."""

    # Lines in screen order.
    fields = FieldSerializer(many=True, read_only=True)

    class Meta:
        """Fields sent to the screen."""

        # Model.
        model = Extraction
        # Columns.
        fields = [
            "id",
            "kind",
            "status",
            "reader",
            "overall_confidence",
            "page_count",
            "attachment",
            "email",
            "fields",
        ]


@api_view(["GET"])
def extraction_detail(request: Request, pk: int) -> Response:
    """Purpose:  Show one extraction and its lines.
    Inputs:   request - signed-in request; pk - extraction id.
    Output:   the extraction with its fields.
    Errors:   NotFound, AccessDenied.
    Security: OWASP A01 - view right of the document's area.
    Scope:    SOW steps 1-4
    """
    # Record with its lines.
    extraction = get_or_404(Extraction.objects.prefetch_related("fields"), pk)
    # View right for its area.
    require_view(request.user, area_of(extraction))
    # Serialised answer.
    return Response(ExtractionSerializer(extraction).data)


@api_view(["PATCH"])
def field_edit(request: Request, pk: int) -> Response:
    """Purpose:  Save the user's corrected value for one line.
    Inputs:   request - body {"value": text}; pk - field id.
    Output:   the saved line.
    Errors:   NotFound, AccessDenied, InvalidTransition, ValidationFailed.
    Security: rules enforced in review.edit_field.
    Scope:    SOW steps 1-4
    """
    # Line to change.
    field = get_or_404(ExtractedField.objects.select_related("extraction"), pk)
    # Change it.
    saved = edit_field(field, str(request.data.get("value", "")), request.user)
    # Serialised answer.
    return Response(FieldSerializer(saved).data)


@api_view(["POST"])
def field_decide(request: Request, pk: int) -> Response:
    """Purpose:  Approve or reject one line.
    Inputs:   request - body {"decision": "approved" | "rejected"}; pk - field id.
    Output:   the saved line.
    Errors:   NotFound, AccessDenied, InvalidTransition, ValidationFailed.
    Security: rules enforced in review.decide_field.
    Scope:    SOW step 2 (line-wise validation grid)
    """
    # Line to change.
    field = get_or_404(ExtractedField.objects.select_related("extraction"), pk)
    # Change it.
    saved = decide_field(field, str(request.data.get("decision", "")), request.user)
    # Serialised answer.
    return Response(FieldSerializer(saved).data)
