"""Module: plan / the LC plan in the shapes of docs/api/LC_PLAN_API.md.
Scope: decisions D31, D32
"""

from dataclasses import dataclass, field

from apps.core.errors import AppError
from apps.core.providers import file_store
from apps.core.values import as_dict, as_number, ident, iso_day, iso_minute, mail_ref
from apps.mailbox.panel import thresholds
from apps.plan import columns, hooks
from apps.plan.book import open_book
from apps.plan.fields import FIELDS, payment_text, vessel_name
from apps.plan.guess import suggestion
from apps.plan.lines import is_locked, missing_of, state_of, supplier_of, vessel_of
from apps.plan.models import LCLine, PlanChange, PlanVersion
from apps.plan.money import rate_of, value_of
from apps.plan.versions import waiting_version
from apps.vessels.records import in_play


@dataclass(frozen=True)
class Page:
    """What every line of one answer needs."""

    # Who asks.
    user: object
    # "High" confidence of the settings, in percent.
    high: int = field(default_factory=lambda: thresholds()["high"])


def texts_part(line: LCLine) -> dict:
    """Purpose:  Bank, supplier and commodity as the plan writes them.
    Inputs:   line - the line.
    Output:   part of the Line shape.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Shown when the master has no such record.
    return {
        "bankText": line.bank_text or None,
        "supplierText": line.supplier_text or None,
        "commodityText": line.commodity_text or None,
    }


def names_part(line: LCLine) -> dict:
    """Purpose:  Trade, vessel, bank, supplier and commodity of a line.
    Inputs:   line - the line.
    Output:   part of the Line shape.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Vessels a user can choose from.
    vessels = in_play(line.trade)
    # Supplier in force.
    supplier = supplier_of(line)
    # Ids with the name as written beside them.
    return {
        "trade": ident(getattr(line.trade, "pk", None)),
        "tradeName": str(line.trade) if line.trade else None,
        "vessel": vessel_name(line) or None,
        "nomination": ident(getattr(vessel_of(line), "pk", None)),
        "vesselChoices": [
            {"id": str(item.pk), "name": item.vessel_name} for item in vessels if len(vessels) > 1
        ],
        "bank": ident(getattr(line.bank, "pk", None)),
        "supplier": ident(getattr(supplier, "pk", None)),
        "commodity": ident(getattr(line.commodity, "pk", None)),
    } | texts_part(line)


def money_part(line: LCLine) -> dict:
    """Purpose:  Date, quantity, rate, value and payment of a line.
    Inputs:   line.
    Output:   fields of the Line shape.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Payment type.
    payment = {"kind": line.payment_kind, "days": line.payment_days, "text": payment_text(line)}
    # Numbers for the screen.
    return {
        "date": iso_day(line.lc_date),
        "qty": as_number(line.quantity_mt),
        "rate": as_number(rate_of(line)),
        "value": as_number(value_of(line)),
        "currency": line.currency,
        "payment": payment,
    }


def changed_by(line: LCLine) -> str | None:
    """Purpose:  Who changed a line by hand last.
    Inputs:   line.
    Output:   the name, or None when nobody did.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Only a change by hand counts.
    return (line.changed_by or None) if line.touched else None


def own_part(line: LCLine) -> dict:
    """Purpose:  Number, state and origin of a line.
    Inputs:   line.
    Output:   part of the Line shape.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The LC, when there is one.
    lc = getattr(line, "lc_application", None)
    # For the screen.
    return {
        "id": str(line.pk),
        "name": str(line),
        "state": state_of(line).value,
        "waitingFor": missing_of(line),
        "locked": is_locked(line),
        "givenOn": iso_day(line.given_on),
        "lcNo": getattr(lc, "lc_number", "") or None,
        "changedBy": changed_by(line),
        "fromVersion": getattr(line.version, "number", None),
        "quote": None,
    }


def line_view(line: LCLine, page: Page) -> dict:
    """Purpose:  One LC line for the screens.
    Inputs:   line - the line from live_lines; page - what every line needs.
    Output:   the Line shape.
    Errors:   none.
    Security: OWASP A01 - the quote part hides its rates itself (financing.views).
    Scope:    decisions D31, D32, D34
    """
    # Its own values.
    view = names_part(line) | money_part(line) | own_part(line)
    # Parts of the later modules.
    for part in hooks.PARTS:
        # For example the funding quote.
        view |= part(line, page)
    # Complete.
    return view


def source_of(version: PlanVersion) -> str | None:
    """Purpose:  The email or upload a version came with.
    Inputs:   version - the version with its reading.
    Output:   its id in the mailbox, or None.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # The reading.
    reading = version.extraction
    # An email first, else the uploaded file.
    return mail_ref("in", getattr(reading, "email_id", None)) or mail_ref(
        "up", getattr(reading, "attachment_id", None)
    )


def version_view(version: PlanVersion) -> dict:
    """Purpose:  One version of the plan.
    Inputs:   version.
    Output:   the Version shape.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Fields of the screen.
    return {
        "id": str(version.pk),
        "no": version.number,
        "file": version.filename or None,
        "sender": version.sender or None,
        "receivedAt": iso_minute(version.received_at),
        "lines": version.line_count,
        "mailId": source_of(version),
        "status": version.status,
        "reason": version.reason or None,
        "canUse": version.status == PlanVersion.Status.NOT_USED and bool(version.path),
    }


def question_words(change: PlanChange) -> tuple[str, str | None, str]:
    """Purpose:  The question of a change and the words on its buttons.
    Inputs:   change - a row with an open question.
    Output:   (question, yes, no); no yes button when the value could not be read.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Whether a value was read.
    readable = as_dict(change.value).get("value") is not None
    # An unclear value.
    unclear = (
        ("Is this value read correctly?", "Yes, use it", "No, keep the line as it is")
        if readable
        else ("This value could not be read.", None, "Keep the line as it is")
    )
    # By kind.
    return {
        "missing": ("This line is not in the new plan. Remove it?", "Remove the line", "Keep the line"),
        "conflict": (
            "A person set this value. Use the value of the plan?",
            "Use the plan's value",
            "Keep ours",
        ),
        "lowConfidence": unclear,
    }[change.question]


def question_part(change: PlanChange) -> dict:
    """Purpose:  The question of a change and the words on its two buttons.
    Inputs:   change - the row.
    Output:   question, ask, yes and no; all None when nothing is open.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Nothing to decide.
    if change.result or not change.question:
        # Empty parts.
        return dict.fromkeys(("question", "ask", "yes", "no"))
    # Sentence and buttons.
    ask, yes, no = question_words(change)
    # In the contract's keys.
    return {"question": change.question, "ask": ask, "yes": yes, "no": no}


def label_of(line: LCLine) -> str:
    """Purpose:  Supplier and vessel of a line, to recognise it in the change list.
    Inputs:   line - the line.
    Output:   one text.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Supplier in force, or as written.
    supplier = supplier_of(line) or line.supplier_text
    # Without loose commas.
    return f"{supplier}, {vessel_name(line)}".strip(", ")


def change_view(change: PlanChange) -> dict:
    """Purpose:  One row of the change list.
    Inputs:   change - the row with its line.
    Output:   the Change shape.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Shape.
    return question_part(change) | {
        "id": str(change.pk),
        "line": str(change.line_id),
        "lineName": str(change.line),
        "label": label_of(change.line),
        "what": getattr(FIELDS.get(change.key), "label", "LC line"),
        "from": change.before or None,
        "to": change.after or None,
        "confidence": change.confidence,
        "result": change.result or None,
        "why": change.why or None,
    }


def columns_view(version: PlanVersion) -> dict:
    """Purpose:  What a user needs to say which column is which.
    Inputs:   version.
    Output:   the Columns shape; no sheets when the file cannot be opened.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The last choice.
    saved = columns.saved_columns()
    # A damaged or missing file.
    try:
        # Its sheets.
        book = open_book(file_store().read(version.path))
    except (AppError, OSError):  # failure path
        # Nothing to show.
        book = {}
    # Fields of the screen.
    return {
        "version": str(version.pk),
        "file": version.filename,
        "fields": [{"key": key, "label": label, "needed": needed} for key, label, needed in columns.FIELDS],
        "sheets": columns.samples(book),
        "saved": saved,
        "suggested": suggestion(book),
        "missing": columns.missing_titles(book, saved["columns"]) if saved else [],
    }


def waiting_columns() -> dict | None:
    """Purpose:  The column question, when a version waits for it.
    Inputs:   none.
    Output:   the Columns shape, or None.
    Errors:   none.
    Security: see columns_view.
    Scope:    decision D31
    """
    # The waiting version.
    version = waiting_version()
    # Its columns.
    return columns_view(version) if version else None
