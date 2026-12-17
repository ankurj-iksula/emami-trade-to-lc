"""Module: extraction / extraction service.
Reads an email's body and files, asks the AI adapter what the email is and what it says, and saves
one Extraction with one ExtractedField per expected field. It never changes a business record;
routing.py hands the result to the step module that owns it.
Scope: SOW steps 1-4 (read, OCR, extract, store), D17 (scanned documents)
"""

from dataclasses import dataclass

from django.db import transaction

from apps.core.errors import AppError
from apps.core.storage import sha256_of
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.readings import FieldReading
from apps.extraction.schemas import fields_for
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail

# Characters of text the classifier sees; the start of a document says what it is.
CLASSIFY_CHARS = 4000


@dataclass(frozen=True)
class SourceText:
    """All readable text of one email: body plus every readable file."""

    # Combined text.
    text: str
    # Reader used for the files, or "email_body".
    reader: str
    # Pages read across files.
    page_count: int


class ExtractionService:
    """Turns an email or an uploaded file into a reviewed-field extraction."""

    def __init__(self, reader, ai, store) -> None:
        """Purpose:  Keep the collaborators.
        Inputs:   reader - DocumentReader; ai - AI adapter; store - file store.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-4
        """
        # Text reader.
        self.reader = reader
        # Classifier and extractor.
        self.ai = ai
        # File store.
        self.store = store

    def file_text(self, attachment: Attachment) -> tuple[str, str, int]:
        """Purpose:  Read one stored file into text.
        Inputs:   attachment - the stored file.
        Output:   (text, reader name, pages); empty text for unreadable files.
        Errors:   none; an unreadable file is skipped so the rest of the email still counts.
        Security: OWASP A10 - failure is recorded as empty text, not hidden as success.
        Scope:    SOW steps 1-4
        """
        try:
            # Read through the chosen reader.
            result = self.reader.read(
                attachment.filename, attachment.content_type, self.store.read(attachment.blob_path)
            )
        except AppError:  # failure path
            # Unsupported or unreadable file.
            return "", "", 0
        # Text with the file name as a heading.
        return f"--- file: {attachment.filename} ---\n{result.text}", result.reader, result.page_count

    def email_text(self, email: InboundEmail) -> SourceText:
        """Purpose:  Combine an email's body with the text of all its files.
        Inputs:   email - the stored email.
        Output:   the combined text and reading details.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-4
        """
        # Text of every readable file.
        parts = readable(map(self.file_text, email.attachments.all()))
        # Body first, then files.
        text = "\n\n".join([email.body_text] + [part[0] for part in parts])
        # Reader of the first read file, or the body; pages across files.
        return SourceText(text, parts[0][1] if parts else "email_body", sum(part[2] for part in parts))

    def classify(self, email: InboundEmail, source: SourceText) -> str:
        """Purpose:  Decide and store what kind of trade email this is.
        Inputs:   email - the stored email; source - its combined text.
        Output:   the DocumentKind value.
        Errors:   UpstreamFailed when the AI call fails.
        Security: none.
        Scope:    SOW steps 1-4
        """
        # Ask the classifier with the start of the text.
        result = self.ai.classify(email.subject, source.text[:CLASSIFY_CHARS])
        # Store the decision on the email.
        email.kind, email.kind_confidence = result.kind, result.confidence
        # Status follows the decision.
        email.status = (
            InboundEmail.Status.IGNORED
            if result.kind == DocumentKind.OTHER
            else InboundEmail.Status.CLASSIFIED
        )
        # Save the three columns.
        email.save(update_fields=["kind", "kind_confidence", "status"])
        # Kind for the caller.
        return result.kind

    def extract(self, kind: str, source: SourceText, links: dict, hints: str = "") -> Extraction:
        """Purpose:  Read the expected fields of one document and save them for review.
        Inputs:   kind - DocumentKind; source - text; hints - supplier notes;
                  links - {"email": ..., "attachment": ...}.
        Output:   the saved extraction with its fields.
        Errors:   UpstreamFailed when the AI call fails.
        Security: no document text is logged.
        Scope:    SOW steps 1-4
        """
        # Field list for this kind.
        specs = fields_for(kind)
        # AI readings by key.
        readings = {item.key: item for item in self.ai.extract(specs, source.text, hints)}
        # Extraction and its fields together.
        with transaction.atomic():
            # Header row.
            extraction = Extraction.objects.create(
                kind=kind,
                reader=source.reader,
                page_count=source.page_count,
                model_name=type(self.ai).__name__,
                status=Extraction.Status.READY,
                **links,
            )
            # One field row per expected field, in screen order.
            save_fields(extraction, specs, readings)
        # Saved extraction.
        return extraction


def readable(parts) -> list[tuple[str, str, int]]:
    """Purpose:  Keep only the files that gave text.
    Inputs:   parts - (text, reader, pages) per file.
    Output:   the parts with text.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Empty text means unreadable.
    return [part for part in parts if part[0]]


def save_fields(extraction: Extraction, specs, readings: dict[str, FieldReading]) -> None:
    """Purpose:  Save one field row per expected field and the average confidence.
    Inputs:   extraction - header row; specs - expected fields; readings - AI readings by key.
    Output:   none.
    Errors:   none beyond database errors.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Empty reading for fields the AI did not return.
    rows = [
        ExtractedField(
            extraction=extraction,
            key=spec.key,
            label=spec.label,
            group=spec.group,
            position=index,
            extracted_value=readings.get(spec.key, FieldReading(spec.key, "", 0.0)).value,
            confidence=readings.get(spec.key, FieldReading(spec.key, "", 0.0)).confidence,
            source_hint=readings.get(spec.key, FieldReading(spec.key, "", 0.0)).source_hint,
        )
        for index, spec in enumerate(specs)
    ]
    # One insert for all rows.
    ExtractedField.objects.bulk_create(rows)
    # Average over all expected fields, so missing fields lower the score.
    extraction.overall_confidence = sum(row.confidence for row in rows) / len(rows) if rows else 0.0
    # Save the score.
    extraction.save(update_fields=["overall_confidence"])


def ingest_upload(service: ExtractionService, upload: dict, kind: str, user) -> Extraction:
    """Purpose:  Store a file a user uploaded by hand and extract its fields.
    Inputs:   service - the extraction service; upload - {"name", "content_type", "content"};
              kind - DocumentKind; user - who uploaded.
    Output:   the saved extraction linked to the stored file.
    Errors:   ValidationFailed for unreadable files; UpstreamFailed when AI or OCR fails.
    Security: OWASP A04 - type and size checked by the API; stored path built from a hash.
    Scope:    SOW step 2 (manual upload, no Trade Confirmation)
    """
    # File into storage.
    path = service.store.save("uploads", upload["name"], upload["content"])
    # Attachment row with the uploader.
    attachment = Attachment.objects.create(
        filename=upload["name"][:255],
        content_type=upload["content_type"][:120],
        size_bytes=len(upload["content"]),
        blob_path=path,
        sha256=sha256_of(upload["content"]),
        uploaded_by=user,
    )
    # Text of the file.
    read = service.reader.read(attachment.filename, attachment.content_type, upload["content"])
    # Fields for review.
    return service.extract(
        kind, SourceText(read.text, read.reader, read.page_count), {"attachment": attachment}
    )
