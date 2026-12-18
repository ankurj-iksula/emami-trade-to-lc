"""Module: extraction / extraction service.
Reads an email's body and files, asks the AI adapter what the email is and what it says, and saves
one Extraction with one ExtractedField per expected field. It never changes a business record;
routing.py hands the result to the step module that owns it.
Scope: SOW steps 1-4 (read, OCR, extract, store), D17 (scanned documents)
"""

import logging
from dataclasses import dataclass

from django.db import transaction

from apps.core.errors import AppError, UpstreamFailed, ValidationFailed
from apps.core.storage import sha256_of
from apps.core.text import storable
from apps.extraction.differences import body_differences
from apps.extraction.language import is_english
from apps.extraction.models import ExtractedField, Extraction
from apps.extraction.readings import FieldReading
from apps.extraction.schemas import fields_for
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail

# Characters of text the classifier sees; the start of a document says what it is.
CLASSIFY_CHARS = 4000
# Structured extraction log.
log = logging.getLogger("trade_lc.extraction")


@dataclass(frozen=True)
class SourceText:
    """All readable text of one email: body plus every readable file."""

    # Combined text.
    text: str
    # Reader used for the files, or "email_body".
    reader: str
    # Pages read across files.
    page_count: int
    # The email body alone (empty for an upload).
    body: str = ""
    # The text of the files alone.
    files: str = ""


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
        return (
            f"--- file: {attachment.filename} ---\n{storable(result.text)}",
            result.reader,
            result.page_count,
        )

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
        # File text alone.
        files = "\n\n".join(part[0] for part in parts)
        # Body first, then files.
        text = "\n\n".join(filter(None, [email.body_text, files]))
        # Reader of the first read file, or the body; pages across files.
        reader = parts[0][1] if parts else "email_body"
        # Both parts kept apart for the body-against-file check (default Q2).
        return SourceText(text, reader, sum(part[2] for part in parts), email.body_text, files)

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
        # Another language is shown in the mail list, whatever the kind.
        email.not_english = not is_english(source.text)
        # Save the four columns.
        email.save(update_fields=["kind", "kind_confidence", "status", "not_english"])
        # Kind for the caller.
        return result.kind

    def keep_kind(self, email: InboundEmail, kind: str) -> str:
        """Purpose:  Store the kind of an email that a rule recognised.
        Inputs:   email - the email; kind - its kind.
        Output:   the kind.
        Errors:   none.
        Security: no content leaves the system.
        Scope:    decision D31
        """
        # A rule is sure.
        email.kind, email.kind_confidence, email.status = kind, 1.0, InboundEmail.Status.CLASSIFIED
        # Stored.
        email.save(update_fields=["kind", "kind_confidence", "status"])
        # For the pipeline.
        return kind

    def extract(self, kind: str, source: SourceText, links: dict, hints: str = "") -> Extraction:
        """Purpose:  Read the expected fields of one document and save them for review.
        Inputs:   kind - DocumentKind; source - text; hints - supplier notes;
                  links - {"email": ..., "attachment": ...}.
        Output:   the saved extraction with its fields.
        Errors:   UpstreamFailed when the AI call fails.
        Security: no document text is logged.
        Scope:    SOW steps 1-4
        """
        # Field list for this kind; a kind without one has its own reader.
        specs = fields_for(kind)
        # Whether the document can be read.
        english = not specs or is_english(source.text)
        # AI readings by key, with the body values that differ from the file; nothing to read stays empty.
        readings, body_values = (
            self.readings(specs, source, hints) if specs and english and source.text.strip() else ({}, {})
        )
        # Extraction and its fields together.
        with transaction.atomic():
            # Header row.
            extraction = Extraction.objects.create(
                kind=kind,
                reader=source.reader,
                page_count=source.page_count,
                model_name=type(self.ai).__name__,
                status=Extraction.Status.READY,
                not_english=not english,
                **links,
            )
            # One field row per expected field, in screen order.
            save_fields(extraction, specs, readings, body_values)
        # Saved extraction.
        return extraction

    def readings(self, specs, source: SourceText, hints: str) -> tuple[dict, dict]:
        """Purpose:  Read the fields; when an email has both a body and files, read each apart.
        Inputs:   specs - expected fields; source - the text; hints - supplier hints.
        Output:   (readings by key, body values that differ from the file by key).
        Errors:   UpstreamFailed from the AI client.
        Security: none.
        Scope:    BRD S1-D01; default Q2 (the file wins, a different body value is shown)
        """
        # One source only: one reading.
        if not (source.body.strip() and source.files.strip()):
            # Readings of the whole text, no body differences.
            return by_key(self.ai.extract(specs, source.text, hints)), {}
        # File and body read apart.
        files = by_key(self.ai.extract(specs, source.files, hints))
        # Body readings.
        body = by_key(self.ai.extract(specs, source.body, hints))
        # File value wins; the body fills a gap.
        return merge_readings(files, body), body_differences(files, body)


def by_key(items) -> dict:
    """Purpose:  Readings keyed by field key.
    Inputs:   items - FieldReading list.
    Output:   dict key -> FieldReading.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4
    """
    # Keyed.
    return {item.key: item for item in items}


def merge_readings(files: dict, body: dict) -> dict:
    """Purpose:  Use the file reading of each field, or the body reading where the file has none.
    Inputs:   files, body - readings by key.
    Output:   readings by key.
    Errors:   none.
    Security: none.
    Scope:    default Q2
    """
    # Every key either side knows.
    keys = files.keys() | body.keys()
    # File first.
    return {
        key: files[key] if key in files and files[key].value else body.get(key, files.get(key))
        for key in keys
    }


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


def save_fields(extraction: Extraction, specs, readings: dict, body_values: dict | None = None) -> None:
    """Purpose:  Save one field row per expected field and the average confidence.
    Inputs:   extraction - header row; specs - expected fields; readings - AI readings by key;
              body_values - body values that differ from the file, by key.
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
            extracted_value=storable(readings.get(spec.key, FieldReading(spec.key, "", 0.0)).value),
            confidence=readings.get(spec.key, FieldReading(spec.key, "", 0.0)).confidence,
            source_hint=storable(readings.get(spec.key, FieldReading(spec.key, "", 0.0)).source_hint, 120),
            body_value=(body_values or {}).get(spec.key, ""),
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
    Errors:   UpstreamFailed when the AI service fails; a file that cannot be read gives empty fields.
    Security: OWASP A04 - type and size checked by the API; stored path built from a hash.
    Scope:    SOW step 2 (manual upload, no Trade Confirmation); defaults Q-S1-M01-1, Q-P-X23-1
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
    # Text for the fields; a kind without fields has its own reader.
    text = upload_text(service, attachment, upload) if fields_for(kind) else SourceText("", "own_reader", 0)
    # Fields for review.
    return service.extract(kind, text, {"attachment": attachment})


def upload_text(service: ExtractionService, attachment: Attachment, upload: dict) -> SourceText:
    """Purpose:  The text of an uploaded file, or no text when the file cannot be read.
    Inputs:   service; attachment - the stored file; upload - its parts.
    Output:   the text; empty for an unreadable file and when the OCR service fails, so the file is kept
              and the user types the fields by hand.
    Errors:   none.
    Security: none.
    Scope:    defaults Q-S1-M01-1, Q-S2-M01-1, Q-P-X23-1
    """
    try:
        # Read through the chosen reader.
        read = service.reader.read(attachment.filename, attachment.content_type, upload["content"])
    except (ValidationFailed, UpstreamFailed) as error:  # failure path
        # Seen in the log, without the file name.
        log.warning("upload_not_read", extra={"event": "upload_not_read", "code": error.code})
        # Kept, with nothing read.
        return SourceText("", "unreadable", 0)
    # As read.
    return SourceText(read.text, read.reader, read.page_count)
