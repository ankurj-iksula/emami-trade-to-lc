"""Module: plan / where an LC plan comes from.
Finds the Excel file in an email or an upload, and says who sent it. Only finance changes the plan by email.
Scope: decisions D31, D43; BRD S4-A02
"""

import re

from django.conf import settings

from apps.core.errors import AppError
from apps.core.names import display_name
from apps.core.people import person_with
from apps.core.providers import file_store
from apps.core.roles import Area
from apps.extraction.models import Extraction
from apps.mailbox.models import Attachment, DocumentKind, InboundEmail
from apps.mailbox.outbound import domain_of
from apps.masters.models import setting
from apps.plan import columns
from apps.plan.book import open_book

# Excel files, also the old kind.
EXCEL = re.compile(r"\.xls[xm]?$", re.IGNORECASE)
# Words that name an LC plan.
PLAN_WORDS = re.compile(r"\blc\b.{0,20}\b(plan|planning|schedule)\b", re.IGNORECASE)


def excel_files(email: InboundEmail) -> list[Attachment]:
    """Purpose:  The Excel files of an email.
    Inputs:   email.
    Output:   attachments in their order.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # By their names.
    return [item for item in email.attachments.order_by("pk") if EXCEL.search(item.filename)]


def has_columns(item: Attachment) -> bool:
    """Purpose:  Say whether a file has the columns of the plan.
    Inputs:   item - an Excel file.
    Output:   True or False.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The choice of the user.
    saved = columns.saved_columns()
    # A damaged or missing file has none.
    try:
        # Any sheet with the columns.
        return bool(saved) and bool(
            columns.tables_in(open_book(file_store().read(item.blob_path)), saved["columns"])
        )
    except (AppError, OSError):  # failure path
        # Not the plan.
        return False


def recognise(email: InboundEmail) -> str | None:
    """Purpose:  Recognise an LC plan email without the AI.
    Inputs:   email.
    Output:   the document kind, or None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Only emails of the company.
    files = excel_files(email) if is_ours(email.sender) else []
    # By the words or by the columns.
    is_plan = any(
        PLAN_WORDS.search(f"{email.subject} {item.filename}") or has_columns(item) for item in files
    )
    # The kind.
    return DocumentKind.LC_PLAN if is_plan else None


def is_ours(sender: str) -> bool:
    """Purpose:  Say whether an address belongs to the company.
    Inputs:   sender.
    Output:   True or False.
    Errors:   none.
    Security: OWASP A01 - the exact domain, not a part of it.
    Scope:    decisions D31, D32
    """
    # Same domain.
    return domain_of(sender) == settings.COMPANY_MAIL_DOMAIN.lower()


def is_finance(sender: str) -> bool:
    """Purpose:  Say whether a plan from this address may be used without a person.
    Inputs:   sender.
    Output:   True for a user with the go-ahead right, and for the finance address of the company settings.
    Errors:   none.
    Security: OWASP A01 - a colleague who forwards an old plan changes nothing.
    Scope:    decisions D31, D32
    """
    # The shared address of finance.
    shared = {address.strip().lower() for address in setting("finance_email").split(",")} - {""}
    # That one, or a person of finance.
    return sender.lower() in shared or person_with(sender, Area.GO_AHEAD) is not None


def file_of(extraction: Extraction) -> Attachment | None:
    """Purpose:  The Excel file of a plan email or upload.
    Inputs:   extraction.
    Output:   the file with the plan columns, else the first Excel file, else None.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Candidates.
    files = excel_files(extraction.email) if extraction.email else [extraction.attachment]
    # Best one first.
    return next(filter(has_columns, files), None) or next(iter(files), None)


def origin_of(extraction: Extraction) -> tuple[str, object]:
    """Purpose:  Who sent a plan and when.
    Inputs:   extraction.
    Output:   (sender, time).
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # By email.
    if extraction.email:
        # Address and time.
        return extraction.email.sender, extraction.email.received_at
    # By upload.
    return display_name(extraction.attachment.uploaded_by) or "", extraction.created_at
