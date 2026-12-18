"""Module: core / the audit log as the audit screen shows it.
Gives the newest audit rows in the screen shape, and the same rows with the screen's filters applied
for the Excel export. The old and new value of a bank's quote are shown only to users who may view
financing.
Scope: BRD S6-F17, S6-A06; default Q-S6-A06-1; API_CONTRACT GET /audit
"""

import re
from datetime import date

from apps.core.models import AuditEntry
from apps.core.names import display_name
from apps.core.roles import Area, can_view

# Audit rows shown at once.
AUDIT_LIMIT = 500
# Field names of quote values start with this (apps/financing/quote_edit.py).
QUOTE_FIELD = "Quote: "
# Shown instead of a quote value the user may not see.
HIDDEN = "Hidden"
# Record name with its id, for example "reports.GeneratedReport 5".
RECORD = re.compile(r"^([a-z]+\.[A-Za-z]+) (\S+)$", re.ASCII)
# A trade as the screen writes it.
TRADE = re.compile(r"T-\d+", re.ASCII)
# Date as stored in a sentence.
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
# Plain names of the records the screen names itself.
RECORD_NAMES = {
    "trades.Trade": "T-",
    "extraction.Extraction": "Email reading ",
    "vessels.VesselNomination": "Vessel nomination ",
    "mailbox.Email": "Email ",
    "plan.LCLine": "LC-",
    "plan.PlanVersion": "LC plan version ",
    "lc.LCApplication": "LC draft ",
}


def is_hidden(row: AuditEntry, financing: bool) -> bool:
    """Purpose:  Say whether a row's values are a bank's quote the reader may not see.
    Inputs:   row - the stored audit row; financing - the reader may view financing.
    Output:   True for a quote value without the financing view right.
    Errors:   none.
    Security: Q-S6-A06-1 - covers the funding code and the confirmation cost.
    Scope:    default Q-S6-A06-1
    """
    # Quote values only.
    return row.field.startswith(QUOTE_FIELD) and not financing


def changed_value(row: AuditEntry, financing: bool) -> dict:
    """Purpose:  The field a row is about, with its value before and after.
    Inputs:   row - the stored audit row; financing - the reader may view financing.
    Output:   {field, from, to}, or {} when the row is not about one field; an empty value is None.
    Errors:   none.
    Security: for the audit log only, never sent with a trade's open history; a quote value reads
              "Hidden" without the financing view right.
    Scope:    BRD S2-A05, S5-A08; default Q-S6-A06-1
    """
    # Not a changed field.
    if not row.field:
        # Nothing to add.
        return {}
    # The change is shown, its values are not.
    if is_hidden(row, financing):
        # Plain word.
        return {"field": row.field, "from": HIDDEN, "to": HIDDEN}
    # An empty value is null.
    return {"field": row.field, "from": row.old_value or None, "to": row.new_value or None}


def sentence(row: AuditEntry, financing: bool) -> str:
    """Purpose:  A row as one sentence with its old and new value, for the history of one record.
    Inputs:   row - the stored row; financing - whether the reader may see bank terms.
    Output:   for example "LC-12: changed Quantity (MT) (1000 to 1100)".
    Errors:   none.
    Security: default Q-S6-A06-1 - a quote value reads "Hidden" without the financing view right.
    Scope:    decision D32
    """
    # The field with its values, if the row has one.
    changed = changed_value(row, financing)
    # Values behind the note.
    values = f" ({changed['from'] or 'empty'} to {changed['to'] or 'empty'})" if changed else ""
    # One sentence.
    return f"{row.note}{values}"


def audit_row(row: AuditEntry, financing: bool) -> dict:
    """Purpose:  One audit row in the AuditEntry shape {t, who, what, ref, field?, from?, to?}.
    Inputs:   row - the stored audit row with its actor; financing - the reader may view financing.
    Output:   the screen dict.
    Errors:   none.
    Security: OWASP A09 - read only; changed values are shown in this log only.
    Scope:    BRD S6-F17
    """
    # The system acts with no user.
    who = display_name(row.actor, "System")
    # Trade id when the row belongs to a trade, else the record.
    ref = row.trade_ref or f"{row.record_type} {row.record_id}"
    # Screen shape.
    return {
        "t": row.created_at.isoformat(timespec="minutes"),
        "who": who,
        "what": row.note or row.action,
        "ref": ref,
    } | changed_value(row, financing)


def newest_rows(user) -> list[dict]:
    """Purpose:  The rows of the audit screen, newest first.
    Inputs:   user - who reads them; the caller checks the audit right.
    Output:   list of AuditEntry dicts (at most 500).
    Errors:   none.
    Security: Q-S6-A06-1 - see changed_value.
    Scope:    BRD S6-F17
    """
    # Financing view right.
    financing = can_view(user, Area.FINANCING)
    # Newest rows with their actors.
    rows = AuditEntry.objects.select_related("actor").order_by("-created_at", "-pk")[:AUDIT_LIMIT]
    # Screen shape.
    return [audit_row(row, financing) for row in rows]


def shown_ref(ref: str) -> str:
    """Purpose:  What a row is about in the screen's words.
    Inputs:   ref - "12", "trades.Trade 12" or "reports.GeneratedReport 5".
    Output:   "T-12", "T-12" or "Generated report 5".
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17 (the Area filter of the audit screen)
    """
    # Record name and id.
    found = RECORD.match(ref)
    # A trade id, or any other text.
    if found is None:
        # Trades are shown as T-12.
        return f"T-{ref}" if ref.isdigit() else ref
    # The model's name in words: "GeneratedReport" reads "Generated report".
    words = re.sub(r"([a-z])([A-Z])", lambda m: f"{m[1]} {m[2].lower()}", found[1].split(".")[1])
    # Own name, else those words, then the id.
    return RECORD_NAMES.get(found[1], f"{words} ") + found[2]


def shown_dates(text: str) -> str:
    """Purpose:  A sentence with its dates written as on screen.
    Inputs:   text - for example "Set the issue date to 2027-01-05".
    Output:   "Set the issue date to 05 Jan 2027"; digits that are no date stay as they are.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F17
    """

    def worded(found) -> str:
        """Purpose:  One date in words.
        Inputs:   found - the match of a date.
        Output:   "05 Jan 2027", or the text itself when it is no real date.
        Errors:   none.
        Security: none.
        Scope:    BRD S6-F17
        """
        try:
            # Day, short month, year.
            return f"{date.fromisoformat(found[0]):%d %b %Y}"
        except ValueError:  # failure path
            # Not a date.
            return found[0]

    # Every date in the sentence.
    return ISO_DATE.sub(worded, text)


def screen_row(row: dict) -> dict:
    """Purpose:  An audit row with the words the screen shows.
    Inputs:   row - AuditEntry dict.
    Output:   the same keys; "what" with worded dates, "ref" as T-12 or a record name.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Two keys differ on screen.
    return row | {"what": shown_dates(row["what"]), "ref": shown_ref(row["ref"])}


def in_area(row: dict, area: str) -> bool:
    """Purpose:  Test a row against the screen's Area filter.
    Inputs:   row - a screen_row; area - "Trades", or one exact reference.
    Output:   True on a match.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Any trade, or exactly that record.
    return bool(TRADE.fullmatch(row["ref"])) if area == "Trades" else row["ref"] == area


def has_words(row: dict, words: str) -> bool:
    """Purpose:  Test a row against the screen's search box.
    Inputs:   row - a screen_row; words - the text typed.
    Output:   True when the row's text contains it, whatever the case.
    Errors:   none.
    Security: hidden quote values cannot be searched, as the row does not hold them.
    Scope:    BRD S6-A06
    """
    # The texts the screen searches, in its order.
    texts = [row.get(key) or "" for key in ("what", "ref", "who", "field", "from", "to")]
    # Contained.
    return words.strip().lower() in " ".join(texts).lower()


# Screen filter to its test(row, value).
TESTS = {
    "q": has_words,
    "who": lambda row, value: row["who"] == value,
    "ref": in_area,
    "edits": lambda row, _value: "field" in row,
}


def filtered_rows(filters: dict[str, str], user) -> list[dict]:
    """Purpose:  The rows the audit screen shows with its filters set.
    Inputs:   filters - keys of TESTS only, checked by the caller; user - who reads them.
    Output:   list of screen_row dicts, newest first.
    Errors:   none.
    Security: see newest_rows.
    Scope:    BRD S6-A06; default Q-S6-A06-1
    """
    # As the screen shows them.
    rows = [screen_row(row) for row in newest_rows(user)]
    # Every filter together.
    return [row for row in rows if all(TESTS[key](row, value) for key, value in filters.items())]
