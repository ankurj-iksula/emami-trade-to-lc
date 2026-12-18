"""Module: tests / company settings and the master workbook.
Checks the company settings API, the reference rates list, and that the Excel loader saves with the
screen checks, all or nothing, without doubling a record.
Scope: D27
"""

import pytest
from django.contrib.auth.models import Group, User
from django.core.management import CommandError, call_command
from openpyxl import Workbook

from apps.core.models import AuditEntry
from apps.masters.models import Bank, Port, Supplier, setting

# Every test uses the database.
pytestmark = pytest.mark.django_db

# Titles of the sheets, as in the workbook the client fills.
TITLES = {
    "M1 Suppliers": ["Legal name *", "Short name", "Address *", "Country", "Preferred banks",
                     "Preferred LC type", "Documents required *", "Additional conditions *", "Active"],
    "M2 Banks": ["Bank name *", "Short name *", "Branch", "SWIFT code *", "Email for RFQ *", "Limit (USD)",
                 "Presentation period", "Charges", "Instructions", "Active"],
    "M3 Bank documents": ["Bank short name *", "Document name *", "Order in the pack", "Type *",
                          "Word file name *"],
    "M5 Ports": ["Port name *", "Load or discharge *", "Maximum draft (metres)", "ISPS compliant"],
    "M7 Users": ["Full name *", "Work email *", "Role *", "Second role, if any"],
    "M8 Settings": ["No", "Setting", "What it does", "Value now", "Your value (empty keeps it)"],
}  # fmt: skip
# One good row per sheet (made-up values).
ROWS = {
    "M1 Suppliers": ["Test Supplier SA", "TS", "1 Test Street", "Switzerland", "TB", None,
                     "Invoice\nOrigin paper", "Charges outside", "Yes"],
    "M2 Banks": ["Test Bank", "TB", "Main", "TESTINBB", "desk@bank.example", 440, "21 days",
                 None, None, "Yes"],
    "M3 Bank documents": ["TB", "Application form", 1, "Application form", "form.docx"],
    "M5 Ports": ["Test Port", "Discharge", 12.5, "Yes"],
    "M7 Users": ["Test Person", "test.person@emamiagrotech.com", "Trade", None],
    "M8 Settings": [1, "Applicant name and address", None, None, "Test Buyer Ltd, 1 Test Road"],
}  # fmt: skip


def workbook(folder, **changes) -> str:
    """Purpose:  Write a filled workbook.
    Inputs:   folder - where; changes - {sheet number such as M2: {column index: value}}.
    Output:   its path.
    Errors:   none.
    Security: made-up values only.
    Scope:    D27
    """
    # Empty book.
    book = Workbook()
    # One sheet per master.
    for title, titles in TITLES.items():
        # Changed cells of this sheet.
        changed = changes.get(title[:2], {})
        # Row with the changes.
        row = [changed.get(index, value) for index, value in enumerate(ROWS[title])]
        # Titles in row 4, the record in row 5.
        sheet = book.create_sheet(title)
        # Rows 1 to 3 are text for the reader.
        list(map(sheet.append, ([title], ["Fill one row"], ["Note"], titles, row)))
    # Saved file.
    book.save(folder / "masters.xlsx")
    # Word form with the zip signature.
    (folder / "form.docx").write_bytes(b"PK\x03\x04 test form")
    # Path.
    return str(folder / "masters.xlsx")


def test_workbook_loads_every_sheet_and_again_without_doubles(tmp_path):
    """Purpose:  Every master, the Word form and the setting are saved; a second load doubles nothing.
    Inputs:   tmp_path - pytest folder.
    Output:   none.
    Errors:   AssertionError when a record is missing or doubled.
    Security: none.
    Scope:    D27
    """
    # Loaded twice.
    for _time in range(2):
        # Same file.
        call_command("load_masters", workbook(tmp_path), files=str(tmp_path))
    # One of each.
    bank, supplier = Bank.objects.get(), Supplier.objects.get()
    # Bank values, ready for an RFQ.
    assert (bank.rfq_template, bank.presentation_48) == ("rfq", "21 days")
    # Supplier lists, address and bank.
    assert (supplier.documents_46a, supplier.address) == ("Invoice\nOrigin paper", "1 Test Street")
    # Preferred bank.
    assert list(supplier.preferred_banks.all()) == [bank]
    # Port, form and setting.
    assert (Port.objects.count(), bank.templates.count()) == (1, 1)
    # Applicant.
    assert setting("lc_applicant") == "Test Buyer Ltd, 1 Test Road"
    # User with a role and without a password.
    user = User.objects.get(email="test.person@emamiagrotech.com")
    # Role only.
    assert list(user.groups.values_list("name", flat=True)) == ["Trade"] and not user.has_usable_password()


def test_check_saves_nothing(tmp_path):
    """Purpose:  --check reads the file and keeps nothing.
    Inputs:   tmp_path - pytest folder.
    Output:   none.
    Errors:   AssertionError when something was saved.
    Security: none.
    Scope:    D27
    """
    # Check only.
    call_command("load_masters", workbook(tmp_path), files=str(tmp_path), check=True)
    # Nothing kept, not even audit rows.
    assert not Bank.objects.exists() and not AuditEntry.objects.exists()


@pytest.mark.parametrize(
    ("changes", "text"),
    [
        ({"M2": {3: "BAD"}}, "M2 Banks, row 5: SWIFT code"),
        ({"M2": {4: None}}, "M2 Banks, row 5: Email: fill this cell."),
        ({"M1": {4: "ZZ"}}, 'M1 Suppliers, row 5: No bank has the short name "ZZ".'),
        ({"M5": {1: "Both ways"}}, "M5 Ports, row 5: Type"),
        ({"M7": {2: "Administrator"}}, "M7 Users, row 5: Choose a role from the list."),
        ({"M7": {1: "person@other.example"}}, "M7 Users, row 5: Use an @emamiagrotech.com address."),
        ({"M3": {4: "../form.docx"}}, "M3 Bank documents, row 5: The Word file"),
        ({"M8": {1: "Something else"}}, 'M8 Settings: "Something else" is not a known setting.'),
    ],
)
def test_one_wrong_cell_stops_the_load_and_is_named(tmp_path, changes, text):
    """Purpose:  A wrong cell is named by sheet and row, and nothing is saved.
    Inputs:   tmp_path - pytest folder; changes - the wrong cell; text - expected start of the problem.
    Output:   none.
    Errors:   AssertionError when the problem is not named or something was saved.
    Security: OWASP A01/A03 - no full rights, outside address or outside file from a workbook.
    Scope:    D27
    """
    # Refused.
    with pytest.raises(CommandError) as caught:
        # Wrong cell.
        call_command("load_masters", workbook(tmp_path, **changes), files=str(tmp_path))
    # Named, and nothing kept.
    assert text in str(caught.value) and not Port.objects.exists()


def test_full_administrator_is_never_changed_from_a_file(tmp_path):
    """Purpose:  A row with a superuser's address is refused.
    Inputs:   tmp_path - pytest folder.
    Output:   none.
    Errors:   AssertionError when the load is accepted.
    Security: OWASP A01.
    Scope:    D27; D25
    """
    # Full administrator.
    User.objects.create_superuser("boss", "test.person@emamiagrotech.com", "x" * 14)
    # Refused.
    with pytest.raises(CommandError) as caught:
        # Same address in the file.
        call_command("load_masters", workbook(tmp_path), files=str(tmp_path))
    # Named.
    assert "full administrator" in str(caught.value)


def signed_in(client, role: str) -> None:
    """Purpose:  Sign a made-up user in with one role.
    Inputs:   client - test client; role - role name.
    Output:   none.
    Errors:   none.
    Security: test user only.
    Scope:    tests
    """
    # User with the role.
    user = User.objects.create_user(f"user-{role}")
    # Role group.
    user.groups.add(Group.objects.get(name=role))
    # Session.
    client.force_login(user)


def test_company_settings_read_and_save(client):
    """Purpose:  Every role reads the company settings; the copy address must be a company address.
    Inputs:   client - test client.
    Output:   none.
    Errors:   AssertionError on a wrong status or value.
    Security: OWASP A01/A03.
    Scope:    D27
    """
    # Finance changes masters.
    signed_in(client, "Finance")
    # Saved.
    answer = client.put(
        "/api/settings/company",
        {"applicant": "Test Buyer Ltd", "rfqCc": "desk@emamiagrotech.com"},
        content_type="application/json",
    )
    # Stored values and the read-only domain.
    assert answer.json() == {
        "applicant": "Test Buyer Ltd",
        "rfqCc": "desk@emamiagrotech.com",
        "mailDomain": "emamiagrotech.com",
        "financeEmail": "",
        "askBanks": True,
        "packCheck": True,
    }
    # Another domain is refused.
    outside = client.put(
        "/api/settings/company", {"rfqCc": "desk@other.example"}, content_type="application/json"
    )
    # Validation error.
    assert outside.status_code == 422
    # Trade reads, but does not save.
    signed_in(client, "Trade")
    # Read.
    assert client.get("/api/settings/company").status_code == 200
    # Refused.
    assert (
        client.put("/api/settings/company", {"applicant": "X"}, content_type="application/json").status_code
        == 403
    )


def test_reference_rates_are_an_admin_list(client):
    """Purpose:  The reference rates start with the known ones and an admin changes them.
    Inputs:   client - test client.
    Output:   none.
    Errors:   AssertionError on a wrong list.
    Security: none.
    Scope:    D27
    """
    # Finance changes masters.
    signed_in(client, "Finance")
    # Starting list.
    assert client.get("/api/settings/lists").json()["referenceRates"] == ["LIBOR", "SOFR", "Term-SOFR"]
    # Changed.
    body = client.put("/api/settings/lists", {"referenceRates": ["SOFR"]}, content_type="application/json")
    # New list.
    assert body.json()["referenceRates"] == ["SOFR"]


def test_first_administrator_of_an_empty_server_can_fill_the_masters(client):
    """Purpose:  A full administrator without a team role reads and saves masters and settings.
    Inputs:   client - test client.
    Output:   none.
    Errors:   AssertionError when a set-up page is closed.
    Security: OWASP A01 - trades stay closed without a team role.
    Scope:    D27
    """
    # First administrator, made on the server.
    client.force_login(User.objects.create_superuser("first", "first@emamiagrotech.com", "x" * 14))
    # Every set-up page.
    pages = (
        "masters",
        "rules",
        "templates",
        "settings/lists",
        "settings/company",
        "settings/mailbox",
        "users",
    )
    # All open.
    assert {client.get(f"/api/{page}").status_code for page in pages} == {200}
    # First bank.
    saved = client.put("/api/masters/banks/new", {"name": "Test Bank"}, content_type="application/json")
    # Saved, and trades stay closed.
    assert saved.status_code == 200 and client.get("/api/trades").status_code == 403


def test_user_without_a_role_reads_no_settings(client):
    """Purpose:  A user with no role sees neither masters nor settings.
    Inputs:   client - test client.
    Output:   none.
    Errors:   AssertionError when a page is open.
    Security: OWASP A01.
    Scope:    D27
    """
    # No role.
    client.force_login(User.objects.create_user("nobody"))
    # Closed.
    assert {client.get(f"/api/{page}").status_code for page in ("masters", "settings/company")} == {403}


def test_users_sheet_can_be_left_out(tmp_path):
    """The users wait until their roles are confirmed; a wrong sheet name loads nothing."""
    # A typing mistake.
    with pytest.raises(CommandError, match='No sheet starts with "M77"'):
        # Refused.
        call_command("load_masters", workbook(tmp_path), files=str(tmp_path), skip=["M77"])
    # Nothing loaded.
    assert not Bank.objects.exists()
    # Without the users.
    call_command("load_masters", workbook(tmp_path), files=str(tmp_path), skip=["M7"])
    # The bank only.
    assert Bank.objects.exists() and not User.objects.exists()


def test_empty_isps_cell_is_not_a_yes(tmp_path):
    """A port nobody has checked for ISPS is stored as not known."""
    # No answer in the sheet.
    call_command("load_masters", workbook(tmp_path, M5={3: None}), files=str(tmp_path))
    # Not known.
    assert Port.objects.get().is_isps is None
