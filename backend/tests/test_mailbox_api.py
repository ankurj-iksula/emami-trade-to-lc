"""Module: tests / mailbox, uploads and file serving API.
Mail list, re-read, sync, mail changes, thresholds, uploads and GET /files/{id}: the success shape,
401 for anonymous callers, 403 for the wrong role and 422 for bad input. Uploads refuse a bad type
and a file that is too large; file serving refuses unknown ids and "../" names. Values are made up.
Scope: contract mails, processMails, syncMailbox, updateMail, thresholds, upload, files
"""

import io
from datetime import UTC, datetime

import docx
import pytest

from apps.core.roles import Role
from apps.mailbox.messages import MailMessage
from apps.mailbox.models import InboundEmail
from tests.conftest import TC_TEXT
from tests.helpers import client_for

# Document kind of a trade confirmation.
TC_KIND = "trade_confirmation"


def word_upload(name: str, text: str) -> io.BytesIO:
    """Purpose:  A made-up Word file holding the text, ready for a multipart post.
    Inputs:   name - file name; text - document text.
    Output:   named file object.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Document.
    document = docx.Document()
    # One paragraph per line.
    for line in text.splitlines():
        # Line.
        document.add_paragraph(line)
    # Bytes.
    buffer = io.BytesIO()
    # Save.
    document.save(buffer)
    # Named for the upload.
    buffer.name, _ = name, buffer.seek(0)
    # File.
    return buffer


@pytest.fixture
def email(new_trade):
    """Purpose:  The TC email behind the test trade.
    Inputs:   new_trade - fixture.
    Output:   the InboundEmail.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Only email.
    return InboundEmail.objects.get()


def test_mail_list_shape(api, email):
    """The mail list holds the TC email with its link and body file id."""
    # Call.
    rows = api[0].get("/api/mails").json()
    # The email.
    row = next(row for row in rows if row["id"] == f"in-{email.pk}")
    # Shape.
    assert row["type"] == "tc" and row["trade"] == str(email.trade_id) and row["fileId"] == f"eml-{email.pk}"


def test_mail_list_refusals(make_user, db):
    """Anonymous callers get 401; a user with no role gets 403."""
    # Anonymous.
    assert client_for(None).get("/api/mails").status_code == 401
    # No role.
    assert client_for(make_user()).get("/api/mails").status_code == 403


def test_process_and_sync(api, email, monkeypatch):
    """Re-read queues the chosen emails; sync polls the mailbox and stores the time; bad ids are 422."""
    # Recorded queue calls.
    queued = []
    # No real queue.
    monkeypatch.setattr("apps.extraction.jobs.queue_email", queued.append)
    # No real mailbox.
    monkeypatch.setattr("apps.extraction.jobs.poll_mailbox", lambda: 0)
    # A failed reading can be read again.
    InboundEmail.objects.filter(pk=email.pk).update(status="failed")
    # Re-read.
    answer = api[0].post("/api/mails/process", {"ids": [f"in-{email.pk}"]}, format="json")
    # Queued.
    assert answer.json() == {"processed": 1} and queued == [email.pk]
    # Bad ids.
    assert api[0].post("/api/mails/process", {"ids": ["up-1"]}, format="json").status_code == 422
    # Sync.
    assert api[0].post("/api/mailbox/sync").status_code == 200


def test_mail_patch(api, make_user, email):
    """Marking not relevant works; a bad type is 422; a view-only role gets 403."""
    # Mark.
    answer = api[0].patch(f"/api/mails/in-{email.pk}", {"notRelevant": True}, format="json")
    # Shape.
    assert answer.status_code == 200 and answer.json()["notRelevant"] is True
    # Bad type.
    assert api[0].patch(f"/api/mails/in-{email.pk}", {"type": "zzz"}, format="json").status_code == 422
    # Audit can only view.
    audit = client_for(make_user(Role.AUDIT))
    # Refused.
    assert audit.patch(f"/api/mails/in-{email.pk}", {"notRelevant": False}, format="json").status_code == 403


def test_thresholds(make_user, api, db):
    """An admin saves thresholds; a wrong order is 422; Trade gets 403."""
    # Admin.
    admin = client_for(make_user(Role.FINANCE))
    # Save.
    answer = admin.put("/api/settings/thresholds", {"high": 90, "medium": 70}, format="json")
    # Saved.
    assert answer.status_code == 200 and api[0].get("/api/settings/mailbox").status_code == 200
    # Wrong order.
    assert admin.put("/api/settings/thresholds", {"high": 50, "medium": 70}, format="json").status_code == 422
    # Wrong role.
    assert (
        api[0].put("/api/settings/thresholds", {"high": 90, "medium": 70}, format="json").status_code == 403
    )


def test_upload_tc_word_file(api, mail_world):
    """A TC uploaded as a Word file is read and shown as an uploaded mail."""
    # Upload.
    answer = api[0].post(
        "/api/uploads",
        {"file": word_upload("tc.docx", TC_TEXT), "kind": "trade_confirmation"},
        format="multipart",
    )
    # Shape.
    assert (
        answer.status_code == 201 and answer.json()["type"] == "tc" and answer.json()["id"].startswith("up-")
    )


def upload_status(client, name: str, kind: str = TC_KIND) -> int:
    """Purpose:  Upload one small made-up Word file and give the answer code.
    Inputs:   client - API client; name - file name; kind - document kind.
    Output:   HTTP status code.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # One upload.
    return client.post(
        "/api/uploads", {"file": word_upload(name, "x"), "kind": kind}, format="multipart"
    ).status_code


def test_upload_refuses_bad_files(api, mail_world, settings):
    """Uploads refuse a bad type, an unknown kind and a file that is too large."""
    # Bad type.
    bad = io.BytesIO(b"MZ fake program")
    # Named.
    bad.name = "tool.exe"
    # Refused.
    assert api[0].post("/api/uploads", {"file": bad, "kind": TC_KIND}, format="multipart").status_code == 422
    # Unknown kind.
    assert upload_status(api[0], "a.docx", "not_a_kind") == 422
    # Tiny size limit.
    settings.MAX_UPLOAD_BYTES = 10
    # Too large.
    assert upload_status(api[0], "c.docx") == 422


def test_upload_refuses_wrong_callers(make_user, mail_world):
    """Uploads refuse the wrong role (403) and anonymous callers (401)."""
    # Treasury cannot upload a TC.
    assert upload_status(client_for(make_user(Role.TREASURY)), "b.docx") == 403
    # Anonymous.
    assert upload_status(client_for(None), "d.docx") == 401


def test_files_serving(api, email):
    """The body of an email without files is served as text; unknown ids and "../" names are 404."""
    # Body file.
    answer = api[0].get(f"/api/files/eml-{email.pk}")
    # Plain text, not sniffed.
    assert answer.status_code == 200 and answer["X-Content-Type-Options"] == "nosniff"
    # Unknown prefix.
    assert api[0].get("/api/files/xyz-1").status_code == 404
    # Missing row.
    assert api[0].get("/api/files/att-999999").status_code == 404
    # Path tricks never reach storage.
    assert api[0].get("/api/files/..%2F..%2Fsettings.py").status_code == 404
    # Anonymous.
    assert client_for(None).get(f"/api/files/eml-{email.pk}").status_code == 401


def test_odd_email_is_stored_and_does_not_stop_the_mailbox(mail_world):
    """Too long ids and NUL characters, which PostgreSQL refuses, are made storable; twice is once."""
    # Longer than every column, with the character.
    message = MailMessage("i" * 300, "t" * 400, "a" * 300, "s\x00" * 600, datetime.now(UTC), "Hello\x00 all")
    # Stored once.
    email = mail_world["intake"].store_message(message)
    # The second time it is known.
    assert mail_world["intake"].store_message(message) is None
    # Clean and short enough.
    lengths = [len(email.graph_message_id), len(email.conversation_id), len(email.sender), len(email.subject)]
    # As the columns allow.
    assert (lengths, email.body_text) == ([64, 255, 254, 500], "Hello all")
