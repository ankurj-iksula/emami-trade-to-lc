"""Module: lc / the files of an LC pack.
Lists a pack's documents for the screen (frontend PackDoc), gives the stored files that go into
the bank email, and serves generated files under the "lcd" prefix of GET /api/files/{id}.
Storage paths never leave the server; the screen sees file ids only.
Scope: BRD S5-W16, S5-D06, S5-D08, S5-A06, S5-X04; defaults Q-S5-M05-1, Q-S5-D08-1
"""

from django.conf import settings

from apps.core.providers import file_store
from apps.core.roles import Area, require_view
from apps.lc.models import LCDocument
from apps.mailbox.files import missing, require_trade_view
from apps.mailbox.models import Attachment
from apps.masters.models import BankTemplate

# Content type of each stored format.
CONTENT_TYPES = {
    LCDocument.Format.WORD: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    LCDocument.Format.PDF: "application/pdf",
}


def current_documents(app) -> list[LCDocument]:
    """Purpose:  The files of the pack's latest generation; older files are kept but not current.
    Inputs:   app - the LC application.
    Output:   the files in template order; empty when the documents are out of date.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W16
    """
    # Out of date or never generated.
    if app.generated_at is None:
        # Nothing current.
        return []
    # Made at or after the latest generation.
    return list(app.documents.filter(created_at__gte=app.generated_at).select_related("template"))


def without_pdf(app) -> list[str]:
    """Purpose:  The generated documents that have a Word file and no PDF.
    Inputs:   app - the LC application.
    Output:   document names in pack order; always empty where Word only is allowed (LC_WORD_ONLY).
    Errors:   none.
    Security: none.
    Scope:    BRD S5-M05; default Q-S5-M05-1
    """
    # Files of the latest generation; on a developer machine Word files are enough.
    files = [] if settings.LC_WORD_ONLY else current_documents(app)
    # Templates that have their PDF.
    done = with_pdf(files)
    # The others; each has one file, the Word one.
    return [doc.template.document_name for doc in files if doc.template_id not in done]


def with_pdf(files: list[LCDocument]) -> set[int]:
    """Purpose:  The templates of a generation that have a PDF.
    Inputs:   files - the generated files.
    Output:   template ids.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-M05
    """
    # PDF files only.
    return {doc.template_id for doc in files if doc.file_format == LCDocument.Format.PDF}


def file_id(pk) -> str | None:
    """Purpose:  The screen's id of a generated file.
    Inputs:   pk - the LCDocument id or None.
    Output:   "lcd-<pk>" or None.
    Errors:   none.
    Security: none; the id is not a path.
    Scope:    contract fileUrl
    """
    # Prefixed id.
    return f"lcd-{pk}" if pk else None


def docs_view(app) -> list[dict]:
    """Purpose:  The pack's documents in the PackDoc shape, plus the stamp paper and policy copy lines.
    Inputs:   app - the LC application with its bank.
    Output:   list of PackDoc dicts in template order.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W08, S5-A06, S5-D07, S5-D08
    """
    # Current files by template and format.
    files = {}
    # Group them.
    for doc in current_documents(app):
        # One entry per template.
        files.setdefault(doc.template_id, {})[doc.file_format] = doc.pk
    # The templates used, or the bank's active ones before generation.
    templates = (
        BankTemplate.objects.filter(pk__in=files) if files else app.bank.templates.filter(is_active=True)
    )
    # In pack order.
    rows = list(templates.order_by("sequence", "pk"))
    # Names for the covering letter.
    names = [template.document_name for template in rows]
    # One line per template, then the items the user arranges.
    return [doc_row(t, files.get(t.pk, {}), names) for t in rows] + stamp_rows(rows) + [policy_row(app)]


def stamp_rows(templates: list[BankTemplate]) -> list[dict]:
    """Purpose:  The stamp paper line of a pack whose bank has no stamp paper template.
    Inputs:   templates - the pack's templates.
    Output:   one PackDoc dict the user arranges by hand, with no file; empty when a template covers it.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-D07; default Q-S5-D07-1 (listed only; it stops nothing)
    """
    # Screen shape.
    line = {
        "templateId": None,
        "name": "Stamp paper",
        "kind": "stamp",
        "state": "byHand",
        "wordFileId": None,
        "pdfFileId": None,
    }
    # A bank's own template is filled like any other.
    return [] if any(template.kind == "stamp" for template in templates) else [line]


def doc_row(template: BankTemplate, formats: dict, names: list[str]) -> dict:
    """Purpose:  One template's line in the PackDoc shape.
    Inputs:   template - the bank template; formats - {format: file pk}; names - every document name.
    Output:   the PackDoc dict; a covering letter lists the other documents as enclosures, and pdfMissing
              is true when the Word file is there and its PDF is not.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-D06, S5-W14 (the covering letter lists the enclosures)
    """
    # Kind from the Bank Master when it records one.
    kind = getattr(template, "kind", "") or "other"
    # Screen shape.
    row = {
        "templateId": str(template.pk),
        "name": template.document_name,
        "kind": kind,
        "state": "ready" if formats else "missing",
        "wordFileId": file_id(formats.get(LCDocument.Format.WORD)),
        "pdfFileId": file_id(formats.get(LCDocument.Format.PDF)),
        "pdfMissing": set(formats) == {LCDocument.Format.WORD} and not settings.LC_WORD_ONLY,
    }
    # Enclosures only on the covering letter.
    return row | enclosures_of(template, kind, names)


def enclosures_of(template: BankTemplate, kind: str, names: list[str]) -> dict:
    """Purpose:  The enclosure list of a covering letter.
    Inputs:   template - the bank template; kind - its kind; names - every document name.
    Output:   {"enclosures": [...]} for a covering letter, else {}.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-W14
    """
    # Other documents of the pack.
    others = [name for name in names if name != template.document_name]
    # Only a covering letter lists them.
    return {"enclosures": others} if kind == "covering" else {}


def policy_row(app) -> dict:
    """Purpose:  The marine insurance policy copy as a pack line.
    Inputs:   app - the LC application.
    Output:   the PackDoc dict; missing until the user attaches the file.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-D08; default Q-S5-D08-1
    """
    # Screen shape.
    return {
        "templateId": None,
        "name": "Marine insurance policy copy",
        "kind": "insurance",
        "state": "ready" if app.policy_ref else "missing",
        "wordFileId": None,
        "pdfFileId": app.policy_ref or None,
    }


def policy_path(app) -> str | None:
    """Purpose:  The stored path of the pack's policy copy, for the bank email.
    Inputs:   app - the LC application.
    Output:   the path, or None when no copy is attached.
    Errors:   none.
    Security: the path stays on the server.
    Scope:    BRD S5-D08, S5-X04
    """
    # Prefix and number.
    prefix, _, number = app.policy_ref.partition("-")
    # No copy attached.
    if not number.isdigit():
        # Nothing to send.
        return None
    # An upload, else a generated pack file.
    rows = (
        Attachment.objects.filter(pk=number).values_list("blob_path", flat=True)
        if prefix == "att"
        else LCDocument.objects.filter(pk=number).values_list("path", flat=True)
    )
    # The path.
    return rows.first()


def pack_files(app) -> tuple[str, ...]:
    """Purpose:  Every stored file that goes into the bank email.
    Inputs:   app - the LC application.
    Output:   stored paths: the current Word and PDF files, then the policy copy.
    Errors:   none.
    Security: paths go to the outbound engine only, never to the screen.
    Scope:    BRD S5-X04 (the pack is attached)
    """
    # Generated files.
    paths = [doc.path for doc in current_documents(app)]
    # Policy copy when attached.
    return tuple(paths + [path for path in (policy_path(app),) if path])


def lcd_resolver(pk: int, user) -> tuple[str, str, bytes]:
    """Purpose:  Resolve "lcd-<pk>" for GET /api/files/{id}: one generated pack file.
    Inputs:   pk - the LCDocument id; user - the request user.
    Output:   (file name, content type, bytes).
    Errors:   NotFound when the file does not exist or its trade is hidden; AccessDenied.
    Security: OWASP A01 - the view rules of GET /lcs and GET /trades/{id}; the path stays on the server.
    Scope:    BRD S5-W16, S5-X04 (download for manual submission)
    """
    # The file with its pack.
    doc = LCDocument.objects.select_related("application").filter(pk=pk).first()
    # Missing.
    if doc is None:
        # Same answer as any missing file.
        raise missing()
    # The user must see LCs.
    require_view(user, Area.LC)
    # And the trade.
    require_trade_view(user, doc.application.trade_id)
    # File parts.
    return doc.filename, CONTENT_TYPES[doc.file_format], file_store().read(doc.path)
