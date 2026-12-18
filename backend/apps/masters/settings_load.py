"""Module: masters / settings sheet loader.
Saves the filled values of the settings sheet (M8) of the master workbook with the checks of the admin
screens. An empty cell keeps the value the system has now.
Scope: D27 (every business value is an admin setting)
"""

from apps.core.audit import record_action
from apps.core.errors import AppError, ValidationFailed
from apps.mailbox.panel import save_thresholds, thresholds
from apps.masters import workbook as wb
from apps.masters.company_api import save_company
from apps.masters.lists_api import save_lists
from apps.masters.settings_api import set_limit, set_template, template_rows

# Start of the settings sheet title.
SHEET = "M8"
# Setting name starts and their keys.
NAMES = (
    ("Applicant", "applicant"),
    ("High confidence", "high"),
    ("Low confidence", "medium"),
    ("Vessel age", "age"),
    ("Demurrage", "demurrage"),
    ("Approved class", "classSocieties"),
    ("OGL", "oglStatuses"),
    ("Reference rates", "referenceRates"),
    ("Copy (Cc)", "rfqCc"),
    ("RFQ email subject", "subject"),
    ("RFQ email text", "body"),
    ("Scheduled reports", "reports"),
)
# Columns: setting name and the client's value.
COLUMNS = (("Setting", "name", wb.plain), ("Your value", "value", lambda value: value))


def filled_values(sheet) -> dict:
    """Purpose:  The settings the client filled, by key.
    Inputs:   sheet - the settings sheet.
    Output:   {key: cell value}.
    Errors:   ValidationFailed for a missing column or an unknown setting name.
    Security: OWASP A03 - known settings only.
    Scope:    D27
    """
    # Where the columns are.
    places = wb.title_places(sheet, COLUMNS)
    # Every row.
    rows = [wb.read_row(cells, COLUMNS, places) for _number, cells in wb.filled_rows(sheet)]
    # Filled ones by key.
    return {setting_key(row["name"]): row["value"] for row in rows if wb.plain(row["value"])}


def setting_key(name: str) -> str:
    """Purpose:  The key of a setting written in the sheet.
    Inputs:   name - for example "Vessel age limit (years)".
    Output:   the key, for example "age".
    Errors:   ValidationFailed for an unknown name.
    Security: OWASP A03 - known settings only.
    Scope:    D27
    """
    # First name that starts this way.
    for start, key in NAMES:
        # Match.
        if name.lower().startswith(start.lower()):
            # Key.
            return key
    # Plain message.
    raise ValidationFailed(code="EXCEL_SETTING", message=f'"{name}" is not a known setting.')


def save_confidence(values: dict) -> None:
    """Purpose:  Save the confidence limits; the one left empty keeps its value.
    Inputs:   values - filled settings.
    Output:   none.
    Errors:   ValidationFailed.
    Security: OWASP A09 audited.
    Scope:    D27
    """
    # Given limits over the stored ones.
    body = thresholds() | {key: wb.amount(values[key]) for key in ("high", "medium") if key in values}
    # Checked and saved.
    row = save_thresholds(body)
    # Audit row.
    record_action(None, "THRESHOLDS_SAVED", row, f"Confidence limits: {body['high']} and {body['medium']}")


def save_rfq(values: dict) -> None:
    """Purpose:  Save the RFQ email; the part left empty keeps its text.
    Inputs:   values - filled settings.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of settings_api.set_template.
    Scope:    D27
    """
    # Stored subject and body.
    subject, body = template_rows()["rfq"]
    # Given parts over the stored ones.
    texts = {"subject": subject.value, "body": body.value} | pick(values, "subject", "body")
    # Both start empty, so a first load needs both.
    if not all(text.strip() for text in texts.values()):
        # Plain message.
        raise ValidationFailed(
            code="EXCEL_RFQ", message="Fill both the RFQ subject and the RFQ body; one has no text yet."
        )
    # Saved.
    set_template("rfq", texts, None)


def pick(values: dict, *keys: str) -> dict[str, str]:
    """Purpose:  Some filled settings as text.
    Inputs:   values - filled settings; keys - wanted keys.
    Output:   {key: text} for the filled ones.
    Errors:   none.
    Security: none.
    Scope:    D27
    """
    # Filled ones only.
    return {key: wb.plain(values[key]) for key in keys if key in values}


def save_choices(values: dict) -> None:
    """Purpose:  Save the admin lists that were filled.
    Inputs:   values - filled settings.
    Output:   none.
    Errors:   ValidationFailed.
    Security: checks of lists_api.save_lists.
    Scope:    D27
    """
    # List keys.
    keys = ("classSocieties", "oglStatuses", "referenceRates")
    # Entries split on commas.
    save_lists({key: wb.names(values[key]) for key in keys if key in values}, None)


def refuse_reports(_values: dict) -> None:
    """Purpose:  Say that report schedules are set on screen.
    Inputs:   _values - unused.
    Output:   never returns.
    Errors:   ValidationFailed always.
    Security: none.
    Scope:    D27
    """
    # Plain message.
    raise ValidationFailed(
        code="EXCEL_REPORTS", message="Set report schedules on the MIS screen, then empty this cell."
    )


# Setting keys and the save they share.
SAVERS = (
    (("applicant", "rfqCc"), lambda values: save_company(pick(values, "applicant", "rfqCc"), None)),
    (("high", "medium"), save_confidence),
    (("age",), lambda values: set_limit("age", {"on": True, "limit": wb.amount(values["age"])}, None)),
    (
        ("demurrage",),
        lambda values: set_limit("demurrage", {"on": True, "limit": wb.amount(values["demurrage"])}, None),
    ),
    (("classSocieties", "oglStatuses", "referenceRates"), save_choices),
    (("subject", "body"), save_rfq),
    (("reports",), refuse_reports),
)


def problem_of(save, values: dict) -> list[str]:
    """Purpose:  Run one save.
    Inputs:   save - a save of SAVERS; values - filled settings.
    Output:   [] when saved, else the problem.
    Errors:   none; the problem is returned.
    Security: none.
    Scope:    D27
    """
    try:
        # Checked and saved.
        save(values)
    except AppError as error:  # failure path
        # Plain message.
        return [f"M8 Settings: {error.message}"]
    # Saved.
    return []


def save_values(book, counts: dict) -> list[str]:
    """Purpose:  Save the settings sheet, if the workbook has one.
    Inputs:   book - openpyxl workbook; counts - gets the number of filled settings.
    Output:   problems.
    Errors:   none; problems are returned.
    Security: only known settings are saved.
    Scope:    D27
    """
    # The sheet, if any.
    sheet = next((item for item in book if item.title.startswith(SHEET)), None)
    # Filled settings.
    values: dict = {}
    # Read, or the reason it cannot be read.
    problems = problem_of(lambda store: store.update(filled_values(sheet) if sheet else {}), values)
    # Number of filled settings.
    counts["M8 Settings"] = len(values)
    # Saves that have a filled value; an unreadable sheet has none.
    for _keys, save in filter(lambda saver: values.keys() & set(saver[0]), SAVERS):
        # Saved, or a problem.
        problems += problem_of(save, values)
    # Problems.
    return problems
