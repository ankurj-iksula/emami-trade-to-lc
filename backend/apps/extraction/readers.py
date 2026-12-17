"""Module: extraction / document text readers.
Turns a file into text. Digital PDFs are read with pdfplumber. Scanned pages, images and Word files
go to Azure AI Document Intelligence; without it, Word files are read locally and scans fail clearly.
Scope: SOW steps 1-4 (OCR), D17 (scanned documents)
"""

import io
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from apps.core.errors import UpstreamFailed, ValidationFailed

# Fewer characters per page than this means the PDF is a scan.
MIN_CHARS_PER_PAGE = 40
# Word file type.
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# File extension to file kind.
EXTENSION_KINDS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".tif": "image",
    ".tiff": "image",
}
# Declared type to file kind, used when the name has no known extension.
TYPE_KINDS = {
    "application/pdf": "pdf",
    DOCX_TYPE: "docx",
    "image/png": "image",
    "image/jpeg": "image",
    "image/tiff": "image",
}


@dataclass(frozen=True)
class ReadResult:
    """Text of one document and how it was read."""

    # Full text.
    text: str
    # Reader used: pdf_text, document_intelligence or docx_local.
    reader: str
    # Pages read.
    page_count: int


def kind_of_file(filename: str, content_type: str) -> str:
    """Purpose:  Decide whether a file is a PDF, a Word file, an image, or not readable.
    Inputs:   filename - original name; content_type - MIME type as sent.
    Output:   "pdf", "docx", "image" or "other".
    Errors:   none.
    Security: decided from name and type only; the file is never run.
    Scope:    SOW steps 1-4
    """
    # Extension first, then the declared type.
    return EXTENSION_KINDS.get(Path(filename.lower()).suffix) or TYPE_KINDS.get(content_type, "other")


def pdf_text(content: bytes) -> tuple[str, int]:
    """Purpose:  Read the text layer of a digital PDF.
    Inputs:   content - PDF bytes.
    Output:   (text, page count).
    Errors:   ValidationFailed when the file is not a readable PDF.
    Security: pdfplumber reads only; no scripts in the PDF run.
    Scope:    SOW steps 1-4
    """
    try:
        # Open from memory.
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            # Text of every page, in order.
            pages = [page.extract_text() or "" for page in pdf.pages]
    except Exception as error:  # noqa: BLE001 - pdfplumber raises many parser errors; all mean "unreadable"
        # Typed error the review screen shows.
        raise ValidationFailed(code="PDF_UNREADABLE", message="The PDF could not be read.") from error
    # Pages joined with a page break marker.
    return "\n\f\n".join(pages), len(pages)


def docx_text_local(content: bytes) -> str:
    """Purpose:  Read the paragraphs and table cells of a Word file without Azure.
    Inputs:   content - .docx bytes.
    Output:   the text, one paragraph or table row per line.
    Errors:   ValidationFailed when the file is not a readable Word file.
    Security: python-docx reads XML only; macros are never run.
    Scope:    SOW steps 1-4 (local development)
    """
    # python-docx comes with docxtpl.
    import docx  # noqa: PLC0415 - only needed when Document Intelligence is not configured

    try:
        # Open from memory.
        document = docx.Document(io.BytesIO(content))
    except Exception as error:  # noqa: BLE001 - python-docx raises many parser errors; all mean "unreadable"
        # Typed error the review screen shows.
        raise ValidationFailed(code="DOCX_UNREADABLE", message="The Word file could not be read.") from error
    # Paragraphs, then table rows.
    return "\n".join([paragraph.text for paragraph in document.paragraphs] + table_lines(document))


def table_lines(document) -> list[str]:
    """Purpose:  Turn every table row of a Word file into one "cell: cell" line.
    Inputs:   document - an opened python-docx document.
    Output:   one line per table row, so a label and its value stay together.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-4 (local development)
    """
    # Rows of all tables in document order.
    rows = [row for table in document.tables for row in table.rows]
    # Cells joined per row.
    return [": ".join(cell.text for cell in row.cells) for row in rows]


class DocumentReader:
    """Reads any supported file into text, choosing the cheapest reader that works."""

    def __init__(self, ocr_client=None) -> None:
        """Purpose:  Keep the Document Intelligence client, if configured.
        Inputs:   ocr_client - object with read(content) -> (text, pages), or None.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # None means OCR is not available on this machine.
        self.ocr_client = ocr_client

    def read(self, filename: str, content_type: str, content: bytes) -> ReadResult:
        """Purpose:  Read one file into text.
        Inputs:   filename - original name; content_type - MIME type; content - bytes.
        Output:   the text, the reader used and the page count.
        Errors:   ValidationFailed for unsupported or unreadable files; UpstreamFailed when OCR fails.
        Security: none beyond the readers' own safety.
        Scope:    SOW steps 1-4, D17
        """
        # File kind decides the reader.
        kind = kind_of_file(filename, content_type)
        # Digital PDFs first try the free text layer.
        if kind == "pdf":
            # Text layer.
            return self.read_pdf(content)
        # Word files: OCR service when present, local reader otherwise.
        if kind == "docx":
            # Word reader.
            return self.read_docx(content)
        # Images need OCR.
        if kind == "image":
            # OCR reader.
            return self.ocr(content)
        # Anything else is refused.
        raise ValidationFailed(
            code="FILE_TYPE_UNSUPPORTED", message="Only PDF, Word and image files can be read."
        )

    def read_pdf(self, content: bytes) -> ReadResult:
        """Purpose:  Read a PDF, switching to OCR when it is a scan.
        Inputs:   content - PDF bytes.
        Output:   the read result.
        Errors:   as pdf_text and ocr.
        Security: none.
        Scope:    SOW steps 1-4, D17
        """
        # Text layer first; it costs nothing.
        text, pages = pdf_text(content)
        # Enough text per page means a digital PDF.
        if len(text.strip()) >= MIN_CHARS_PER_PAGE * max(pages, 1):
            # Digital PDF result.
            return ReadResult(text, "pdf_text", pages)
        # Too little text: treat as a scan.
        return self.ocr(content)

    def read_docx(self, content: bytes) -> ReadResult:
        """Purpose:  Read a Word file.
        Inputs:   content - .docx bytes.
        Output:   the read result.
        Errors:   as docx_text_local and ocr.
        Security: none.
        Scope:    SOW steps 1-4
        """
        # Document Intelligence when configured (decided architecture).
        if self.ocr_client:
            # OCR service result.
            return self.ocr(content)
        # Local reader on a developer machine.
        return ReadResult(docx_text_local(content), "docx_local", 1)

    def ocr(self, content: bytes) -> ReadResult:
        """Purpose:  Read a scan or image with Document Intelligence.
        Inputs:   content - file bytes.
        Output:   the read result.
        Errors:   UpstreamFailed when OCR is not configured or fails.
        Security: none.
        Scope:    D17 (scanned documents)
        """
        # No OCR on this machine: say so clearly.
        if not self.ocr_client:
            # The review screen shows this message.
            raise UpstreamFailed(
                code="OCR_NOT_CONFIGURED", message="Scanned documents need Document Intelligence."
            )
        # OCR call.
        text, pages = self.ocr_client.read(content)
        # OCR result.
        return ReadResult(text, "document_intelligence", pages)
