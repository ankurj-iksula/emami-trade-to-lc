"""Module: tests / admin, masters and settings API.
Me, users, roles, audit, masters, rules, templates, lists and bank template files: the success shape,
401 for anonymous callers, 403 for the wrong role and 422 for bad input. Every value is made up.
Scope: contract me, users, roles, audit, masters, rules, templates, lists, bank templates
"""

import io

import docx
import pytest
from django.contrib.auth.models import User

from apps.core.audit import record_action
from apps.core.roles import Role
from apps.masters.models import AppSetting, Bank, BankTemplate, Supplier
from apps.masters.shapes import bank_view, initials, supplier_view
from tests.helpers import client_for

# Made-up company address.
DOMAIN = "@emamiagrotech.com"


def word_file() -> bytes:
    """Purpose:  A small made-up Word file.
    Inputs:   none.
    Output:   .docx bytes.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Document with one line.
    document = docx.Document()
    # Text.
    document.add_paragraph("Test template {{ lc_amount }}")
    # Bytes.
    buffer = io.BytesIO()
    # Save.
    document.save(buffer)
    # Content.
    return buffer.getvalue()


@pytest.fixture
def admin(make_user):
    """Purpose:  A Finance user (masters change right, so an administrator) and its client.
    Inputs:   make_user - fixture.
    Output:   (client, user).
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Finance user.
    user = make_user(Role.FINANCE)
    # Both.
    return client_for(user), user


def test_me_has_access_map_and_areas(admin):
    """Me gives the user name as id, the access per screen area and the rule area flags."""
    # Call.
    body = admin[0].get("/api/me").json()
    # Shape.
    assert body["id"] == admin[1].username and body["isAdmin"] is True
    # Finance edits admin, views MIS.
    assert body["access"]["admin"] == "edit" and body["access"]["mis"] == "view"
    # Old flags kept.
    assert "areas" in body and set(body["access"]) == {
        "mailbox",
        "trade",
        "vessel",
        "financing",
        "lc",
        "mis",
        "admin",
    }


def test_me_refuses_anonymous(db):
    """Anonymous callers get 401."""
    # Call.
    assert client_for(None).get("/api/me").status_code == 401


def test_users_list_and_save(admin):
    """An admin lists users and saves a new one with a role."""
    # New user.
    answer = admin[0].put(
        "/api/users/new-1",
        {"email": "a.tester" + DOMAIN, "name": "A Tester", "role": "Trade", "active": True},
        format="json",
    )
    # Saved.
    assert answer.status_code == 200 and answer.json()["role"] == "Trade"
    # Listed.
    assert any(row["email"] == "a.tester" + DOMAIN for row in admin[0].get("/api/users").json())


def test_users_refuse_bad_email_and_wrong_role(admin, api):
    """A foreign address is 422; a Trade user cannot list users (403)."""
    # Foreign address.
    answer = admin[0].put("/api/users/new-2", {"email": "x@example.com", "active": True}, format="json")
    # Refused.
    assert answer.status_code == 422
    # Wrong role.
    assert api[0].get("/api/users").status_code == 403


def test_user_cannot_switch_self_off(admin):
    """An admin cannot switch their own account off (409)."""
    # Own account.
    body = {"email": "self" + DOMAIN, "name": "Self", "role": "Finance", "active": False}
    # Refused.
    assert admin[0].put(f"/api/users/{admin[1].pk}", body, format="json").status_code == 409


def test_roles_matrix_and_fixed_rules(admin, api):
    """The matrix lists every role; a change is refused with 409; bad cells are 422; others 403."""
    # Matrix.
    matrix = admin[0].get("/api/roles").json()
    # Shape.
    assert len(matrix["roles"]) == len(Role) and matrix["areas"][0]["access"]
    # Valid cell, fixed rules.
    assert (
        admin[0].put("/api/roles", {"area": 0, "role": 0, "access": "view"}, format="json").status_code == 409
    )
    # Bad cell.
    assert (
        admin[0].put("/api/roles", {"area": 99, "role": 0, "access": "x"}, format="json").status_code == 422
    )
    # Wrong role.
    assert api[0].get("/api/roles").status_code == 403


def test_audit_for_audit_role_only(make_user, api):
    """The Audit role reads the audit trail, newest first; Trade gets 403."""
    # One row.
    record_action(api[1], "TEST", User.objects.get(pk=api[1].pk), "Did a test")
    # Audit user.
    rows = client_for(make_user(Role.AUDIT)).get("/api/audit").json()
    # Shape.
    assert rows[0]["what"] == "Did a test" and {"t", "who", "ref"} <= set(rows[0])
    # Wrong role.
    assert api[0].get("/api/audit").status_code == 403


def test_masters_shape_and_null_fields(admin):
    """Masters list every kind; fields the tables do not store are null."""
    # One bank.
    Bank.objects.create(name="Test Bank", swift_code="TESTINBB", limit_usd=5_000_000)
    # Call.
    body = admin[0].get("/api/masters").json()
    # Every kind.
    assert set(body) == {"suppliers", "banks", "commodities", "ports", "vessels"}
    # Limit in millions, used amount not stored.
    assert body["banks"][0]["limitM"] == 5 and body["banks"][0]["usedM"] is None


def test_master_save_and_refusals(admin, api):
    """An admin saves a supplier; bad values are 422; a Trade user gets 403; anonymous 401."""
    # New supplier.
    answer = admin[0].put(
        "/api/masters/suppliers/S-new", {"name": "Test Seller", "country": "Testland"}, format="json"
    )
    # Saved.
    assert answer.status_code == 200 and Supplier.objects.filter(name="Test Seller").exists()
    # Name too long.
    assert admin[0].put("/api/masters/suppliers/S-x", {"name": "x" * 500}, format="json").status_code == 422
    # Wrong role.
    assert api[0].put("/api/masters/suppliers/S-y", {"name": "Y"}, format="json").status_code == 403
    # Anonymous.
    assert client_for(None).get("/api/masters").status_code == 401


def test_rules_save(admin, api):
    """An admin changes the vessel age limit; a bad limit is 422; Trade gets 403 on save."""
    # Rules read by any role.
    assert any(rule["id"] == "age" for rule in api[0].get("/api/rules").json())
    # Save.
    answer = admin[0].put("/api/rules/age", {"on": True, "limit": 20}, format="json")
    # Saved.
    assert answer.status_code == 200 and AppSetting.objects.get(key="vessel_max_age_years").value == "20"
    # Bad limit.
    assert admin[0].put("/api/rules/age", {"on": True, "limit": "x"}, format="json").status_code == 422
    # Wrong role.
    assert api[0].put("/api/rules/age", {"on": False}, format="json").status_code == 403


def test_lists_use_step_settings(admin, api):
    """Lists read and write the Step 3 and Step 5 settings, stored comma-separated."""
    # Save.
    body = {"classSocieties": ["Test Class A", "Test Class B"], "oglStatuses": ["Test OGL"]}
    # Call.
    answer = admin[0].put("/api/settings/lists", body, format="json")
    # Shape and storage.
    assert (
        answer.json() == body | {"referenceRates": ["LIBOR", "SOFR", "Term-SOFR"]}
        and AppSetting.objects.get(key="approved_class_societies").value == "Test Class A, Test Class B"
    )
    # Entries with commas are refused.
    assert admin[0].put("/api/settings/lists", {"classSocieties": ["A, B"]}, format="json").status_code == 422
    # Wrong role.
    assert api[0].put("/api/settings/lists", body, format="json").status_code == 403


def test_bank_template_upload_replace_and_remove(admin, settings, tmp_path):
    """An admin adds a Word template, replaces it (old file kept) and removes it; bad files are 422."""
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path
    # Bank.
    bank = Bank.objects.create(name="Test Bank", swift_code="TESTINBB")
    # Upload.
    url = f"/api/masters/banks/{bank.pk}/templates"
    # First file.
    first = {"file": io.BytesIO(word_file()), "kind": "fema", "name": "Test FEMA"}
    # Named file.
    first["file"].name = "fema.docx"
    # Call.
    answer = admin[0].post(url, first, format="multipart")
    # Added with its kind.
    assert answer.status_code == 200 and answer.json()["templates"][0]["kind"] == "fema"
    # Template id.
    old = BankTemplate.objects.get()
    # Replacement.
    second = {"file": io.BytesIO(word_file()), "kind": "fema", "name": "Test FEMA", "replaces": str(old.pk)}
    # Named file.
    second["file"].name = "fema2.docx"
    # Replace.
    admin[0].post(url, second, format="multipart")
    # Old kept, switched off.
    assert BankTemplate.objects.count() == 2 and not BankTemplate.objects.get(pk=old.pk).is_active
    # Served to the admin.
    new = BankTemplate.objects.get(is_active=True)
    # File.
    assert admin[0].get(f"/api/files/tpl-{new.pk}").status_code == 200
    # Not a Word file.
    bad = {"file": io.BytesIO(b"plain text"), "kind": "fema", "name": "Bad"}
    # Named.
    bad["file"].name = "bad.docx"
    # Refused.
    assert admin[0].post(url, bad, format="multipart").status_code == 422
    # Removed.
    assert admin[0].delete(f"{url}/{new.pk}").json()["templates"] == []


def test_short_names_are_stored_or_made_from_the_name(db):
    """A stored short name wins; without one, banks use initials and suppliers the first word."""
    # Made from the names.
    assert (initials("Union Bank of India"), initials("Indian Bank"), initials("Axis")) == (
        "UBI",
        "IB",
        "Axis",
    )
    # Supplier without a stored short name.
    supplier = Supplier.objects.create(name="Test Seller SA")
    # First word.
    assert supplier_view(supplier)["short"] == "Test"
    # A stored one wins.
    assert bank_view(Bank.objects.create(name="Test Bank", short_name="TB"))["short"] == "TB"


def test_audit_role_sees_admin_area(make_user):
    """The Audit role's /me gives admin "view", so the audit log opens; a Trade user gets "none"."""
    # Audit user.
    audit = client_for(make_user(Role.AUDIT)).get("/api/me").json()["access"]["admin"]
    # Trade user.
    trade = client_for(make_user(Role.TRADE)).get("/api/me").json()["access"]["admin"]
    # Checked.
    assert (audit, trade) == ("view", "none")
