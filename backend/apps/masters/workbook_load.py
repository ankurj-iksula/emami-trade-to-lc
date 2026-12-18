"""Module: masters / master workbook loader.
Saves the records of the filled master workbook with the same checks as the admin screens. A record that
exists (same supplier name, bank short name, HS code, port name, IMO number or work email) is changed,
never doubled. All or nothing: one wrong cell stops the whole load, and every problem is listed.
Scope: D27 (all data comes from masters)
"""

from pathlib import Path

from django.contrib.auth.models import User
from django.db import transaction

from apps.core.admin_api import clean_user, store_user
from apps.core.audit import record_action
from apps.core.errors import AppError, ValidationFailed
from apps.masters import workbook as wb
from apps.masters.banktemplates import DOCX_TYPE, checked_word, keep_template, template_parts
from apps.masters.models import TEMPLATE_KIND_CHOICES, Bank, Commodity, Port, Supplier
from apps.masters.settings_load import save_values
from apps.masters.writers import save_master

# Email template every loaded bank uses for its RFQ.
RFQ_TEMPLATE = "rfq"
# Port types as the screen writes them.
PORT_TYPES = {"load": "Load", "discharge": "Discharge", "load and discharge": "Load and discharge"}


def key_of(row) -> str:
    """Purpose:  The save key of an existing row, or of a new one.
    Inputs:   row - a master row or None.
    Output:   its id, or "new".
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Id of the row found.
    return str(row.pk) if row else "new"


def bank_by_short(short: str) -> Bank:
    """Purpose:  The bank with this short name.
    Inputs:   short - short name from the sheet.
    Output:   the bank.
    Errors:   ValidationFailed when the Banks sheet does not have it.
    Security: none.
    Scope:    D27
    """
    # Any case.
    bank = Bank.objects.filter(short_name__iexact=short).first()
    # Not loaded.
    if bank is None:
        # Plain message.
        raise ValidationFailed(code="EXCEL_BANK", message=f'No bank has the short name "{short}".')
    # Found.
    return bank


def load_bank(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one bank.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of writers.save_master.
    Scope:    D27
    """
    # Same short name.
    row = Bank.objects.filter(short_name__iexact=data["short"]).first()
    # Limit in millions and the field texts, as the screen sends them.
    body = data | {
        "limitM": None if data["limit"] is None else data["limit"] / 1_000_000,
        "bankText": {name: data[name] for name in ("presentation", "charges", "instructions")},
        "rfqTemplateId": getattr(row, "rfq_template", "") or RFQ_TEMPLATE,
    }
    # Saved bank.
    saved = save_master("banks", key_of(row), body, None)
    # The active flag has no screen field.
    Bank.objects.filter(pk=saved.pk).update(is_active=data["active"])


def load_supplier(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one supplier with its preferred banks.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of writers.save_master.
    Scope:    D27
    """
    # Same legal name.
    row = Supplier.objects.filter(name__iexact=data["name"]).first()
    # Banks by short name and the status text of the screen.
    body = data | {
        "banks": [str(bank_by_short(short).pk) for short in data["bankNames"]],
        "status": "Active" if data["active"] else "Draft",
    }
    # Saved.
    save_master("suppliers", key_of(row), body, None)


def load_commodity(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one commodity.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of writers.save_master.
    Scope:    D27
    """
    # Same HS code.
    save_master("commodities", key_of(Commodity.objects.filter(hs_code=data["hs"]).first()), data, None)


def load_port(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one port.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of writers.save_master.
    Scope:    D27
    """
    # Same name.
    row = Port.objects.filter(name__iexact=data["name"]).first()
    # Type as the screen writes it; any other text fails its check.
    body = data | {"type": PORT_TYPES.get(data["type"].lower(), data["type"])}
    # Saved.
    save_master("ports", key_of(row), body, None)


def load_vessel(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one vessel, keyed by its IMO number.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of writers.save_master.
    Scope:    D27
    """
    # Saved.
    save_master("vessels", data["imo"], data, None)


def load_user(data: dict, _files: Path | None) -> None:
    """Purpose:  Save one user with one or two roles.
    Inputs:   data - the row; _files - unused.
    Output:   none.
    Errors:   ValidationFailed, also for "Administrator": full rights are never given from a file.
    Security: OWASP A01 - fixed role names only; company addresses only; no password is set; a superuser
              is never changed from a file.
    Scope:    D27; D25
    """
    # Roles joined as the screen sends them.
    roles = ", ".join(role for role in (data["role"], data["role2"]) if role)
    # Checked values.
    values = clean_user({"name": data["name"], "email": data["email"], "role": roles, "active": True})
    # Saved user.
    user = store_user(user_at(values["email"]), values, True)
    # Audit row.
    record_action(None, "USER_SAVED", user, f"Saved user {user.email}: {roles}")


def user_at(email: str) -> User:
    """Purpose:  The user with this address, or a new one.
    Inputs:   email - checked work email.
    Output:   the user, unsaved when new.
    Errors:   ValidationFailed for a full administrator.
    Security: OWASP A01 - full administrators are changed on the server only, never from a file.
    Scope:    D27; D25
    """
    # Same address, any case.
    user = User.objects.filter(email__iexact=email).first() or User(username=email)
    # Full administrator.
    if user.is_superuser:
        # Plain message.
        raise ValidationFailed(
            code="EXCEL_ADMIN", message="This user is a full administrator. Remove the row."
        )
    # User.
    return user


def word_bytes(files: Path | None, name: str) -> bytes:
    """Purpose:  Read a Word form that was sent with the workbook.
    Inputs:   files - folder of the Word files; name - file name from the sheet.
    Output:   the bytes.
    Errors:   ValidationFailed when no folder is given or the file is not in it.
    Security: OWASP A01 - path traversal: only a file directly inside the folder is read.
    Scope:    D27
    """
    # Name only, never a path.
    path = files / Path(name).name if files else None
    # Must be a file in the folder.
    if path is None or Path(name).name != name or not path.is_file():
        # Plain message.
        raise ValidationFailed(
            code="EXCEL_FILE", message=f'The Word file "{name}" is not in the files folder.'
        )
    # Bytes.
    return path.read_bytes()


def load_document(data: dict, files: Path | None) -> None:
    """Purpose:  Save one bank document; the same file is not stored twice, a changed file replaces it.
    Inputs:   data - the row; files - folder of the Word files.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A04 - Word checks of banktemplates.checked_word.
    Scope:    D27
    """
    # Bank of the form.
    bank = bank_by_short(data["bank"])
    # Checked file.
    upload = checked_word(
        {"name": data["file"], "content_type": DOCX_TYPE, "content": word_bytes(files, data["file"])}
    )
    # Form already in the set under this name.
    row = bank.templates.filter(document_name__iexact=data["name"], is_active=True).first()
    # New or changed file.
    if row is None or template_parts(row)[2] != upload["content"]:
        # Stored.
        row = keep_template(bank, (kind_of(data["kind"]), data["name"], row), upload, None)
    # Type and order as written.
    row.kind, row.sequence = kind_of(data["kind"]), data["order"] or row.sequence
    # Save both.
    row.save(update_fields=["kind", "sequence"])


def kind_of(text: str) -> str:
    """Purpose:  The stored document kind of a type written in the sheet.
    Inputs:   text - for example "Covering letter".
    Output:   the kind, for example "covering".
    Errors:   ValidationFailed for an unknown type.
    Security: OWASP A03 - fixed kinds only.
    Scope:    D27
    """
    # Kind by label.
    kinds = {label.lower(): kind for kind, label in TEMPLATE_KIND_CHOICES}
    # Unknown type.
    if text.lower() not in kinds:
        # Plain message.
        raise ValidationFailed(code="EXCEL_VALUE", message=f'"{text}" is not a document type in the list.')
    # Kind.
    return kinds[text.lower()]


# Sheet start, saver and columns (title start, key, reader), in load order: banks before suppliers.
SHEETS = (
    ("M2", load_bank, (
        ("Bank name", "name", wb.plain), ("Short name", "short", wb.plain), ("Branch", "branch", wb.plain),
        ("SWIFT", "swift", wb.plain), ("Email", "email", wb.plain), ("Limit", "limit", wb.amount),
        ("Presentation", "presentation", wb.plain), ("Charges", "charges", wb.plain),
        ("Instructions", "instructions", wb.plain), ("Active", "active", wb.flag),
    )),
    ("M1", load_supplier, (
        ("Legal name", "name", wb.plain), ("Short name", "short", wb.plain), ("Address", "address", wb.plain),
        ("Country", "country", wb.plain), ("Preferred banks", "bankNames", wb.names),
        ("Preferred LC type", "lcType", wb.plain), ("Documents required", "documents", wb.lines),
        ("Additional conditions", "conditions", wb.lines), ("Active", "active", wb.flag),
    )),
    ("M4", load_commodity, (
        ("Name", "name", wb.plain), ("HS code", "hs", wb.plain), ("Usual origins", "origins", wb.plain),
        ("Quality standard", "spec", wb.plain),
    )),
    ("M5", load_port, (
        ("Port name", "name", wb.plain), ("Load or discharge", "type", wb.plain),
        ("Maximum draft", "draft", wb.amount), ("ISPS", "isps", wb.flag_or_empty),
    )),
    ("M6", load_vessel, (
        ("Vessel name", "name", wb.plain), ("IMO", "imo", wb.plain), ("Flag", "flag", wb.plain),
        ("Year built", "built", wb.amount), ("Deadweight", "dwt", wb.amount), ("Tank", "tankCbm", wb.amount),
        ("Class", "cls", wb.plain), ("P&I", "pi", wb.plain), ("Last drydock", "drydock", wb.day_text),
    )),
    ("M7", load_user, (
        ("Full name", "name", wb.plain), ("Work email", "email", wb.plain), ("Role", "role", wb.plain),
        ("Second role", "role2", wb.plain),
    )),
    ("M3", load_document, (
        ("Bank short name", "bank", wb.plain), ("Document name", "name", wb.plain),
        ("Order", "order", wb.amount), ("Type", "kind", wb.plain), ("Word file", "file", wb.plain),
    )),
)  # fmt: skip


def load_sheet(sheet, saver, columns: tuple, files: Path | None) -> tuple[int, list[str]]:
    """Purpose:  Save every filled row of one sheet.
    Inputs:   sheet - openpyxl sheet; saver - load_bank and so on; columns - its columns; files - folder.
    Output:   (rows saved, problems as "Sheet, row 6: ...").
    Errors:   none; problems are returned.
    Security: each row goes through its saver's checks.
    Scope:    D27
    """
    # Rows and problems.
    rows, problems = wb.filled_rows(sheet), []
    try:
        # Where each column is; only needed when there is something to read.
        places = wb.title_places(sheet, columns) if rows else {}
    except ValidationFailed as error:  # failure path
        # The whole sheet cannot be read.
        return 0, [f"{sheet.title}: {error.message}"]
    # Row by row.
    for number, cells in rows:
        # A problem, or None.
        problem = load_row(saver, (cells, columns, places), files)
        # Named by sheet and row.
        problems += [f"{sheet.title}, row {number}: {problem}"] if problem else []
    # Result.
    return len(rows) - len(problems), problems


def load_row(saver, parts: tuple, files: Path | None) -> str:
    """Purpose:  Save one row.
    Inputs:   saver - load_bank and so on; parts - the arguments of workbook.read_row; files - folder.
    Output:   "" when saved, else the problem.
    Errors:   none; the problem is returned.
    Security: a wrong row leaves nothing behind.
    Scope:    D27
    """
    try:
        # Its own savepoint.
        with transaction.atomic():
            # Read, check and save.
            saver(wb.read_row(*parts), files)
    except AppError as error:  # failure path
        # Plain message.
        return error.message
    # Saved.
    return ""


def load_workbook_sheets(book, files: Path | None, keep: bool) -> tuple[dict[str, int], list[str]]:
    """Purpose:  Load every master sheet and the settings sheet, all or nothing.
    Inputs:   book - openpyxl workbook; files - folder of the Word forms or None; keep - False only checks.
    Output:   ({sheet title: rows saved}, problems); with any problem, or keep False, nothing is kept.
    Errors:   none; problems are returned.
    Security: OWASP A09 - every saved row has its audit row.
    Scope:    D27
    """
    # Rows saved by sheet title.
    counts: dict[str, int] = {}
    # One transaction for the whole file.
    with transaction.atomic():
        # Master sheets, then the settings sheet.
        problems = load_masters(book, files, counts) + save_values(book, counts)
        # Undo everything after a problem or a check.
        transaction.set_rollback(bool(problems) or not keep)
    # Result.
    return counts, problems


def load_masters(book, files: Path | None, counts: dict) -> list[str]:
    """Purpose:  Load the master sheets in order; a sheet that is not in the file is skipped.
    Inputs:   book - openpyxl workbook; files - folder of the Word forms; counts - gets the rows saved.
    Output:   problems.
    Errors:   none; problems are returned.
    Security: none.
    Scope:    D27
    """
    # Problems of every sheet.
    problems = []
    # The sheets that are in the file, in load order.
    found = [(sheet, entry) for entry in SHEETS for sheet in book if sheet.title.startswith(entry[0])]
    # Sheet by sheet.
    for sheet, (_start, saver, columns) in found:
        # Rows and problems.
        counts[sheet.title], wrong = load_sheet(sheet, saver, columns, files)
        # Collected.
        problems += wrong
    # Problems.
    return problems
