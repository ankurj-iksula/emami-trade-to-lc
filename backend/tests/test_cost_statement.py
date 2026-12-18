"""Module: tests / a bank's confirmation cost statement.
A statement uploaded by hand is kept for its trade, attached to the bank's line and shown beside the
quote; only financing viewers see or open it. Every value is made up.
Scope: BRD S4-D04; defaults Q-S4-D04-1, Q-S6-A06-1
"""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.roles import Role
from apps.trades.models import Trade
from tests.helpers import client_for
from tests.test_step_4 import (  # noqa: F401 - shared fixtures
    act,
    allocate,
    at_step_4,
    financing,
    world,
)
from tests.test_upload_kinds import post_upload


def upload_statement(client, trade):
    """Upload one made-up Excel statement for a trade."""
    # An Excel file: kept, never read.
    file = SimpleUploadedFile("statement.xlsx", b"made-up", content_type="application/vnd.ms-excel")
    # As the screen sends it.
    form = {"file": file, "kind": "cost_statement", "trade": str(trade.pk)}
    # The answer.
    return client.post("/api/uploads", form, format="multipart")


@pytest.fixture
def stored(at_step_4, settings, tmp_path):  # noqa: F811
    """The Step 4 world with bank A allocated, a stored statement and the command that attaches it."""
    # Files under the temp folder.
    settings.MEDIA_ROOT = tmp_path
    # Bank A with 5,000 MT.
    allocate(at_step_4, 5000)
    # The statement.
    answer = upload_statement(at_step_4["a"], at_step_4["trade"])
    # Stored.
    assert answer.status_code == 201, answer.json()
    # Its command.
    body = {"type": "setCostStatement", "bank": str(at_step_4["bank"].pk), "fileId": answer.json()["fileId"]}
    # World and command.
    return at_step_4 | {"body": body}


def test_statement_is_shown_with_the_bank(stored):
    """Attached, it is in the financing block by bank; null takes it off again."""
    # Client, trade and bank.
    client, trade, bank = stored["a"], stored["trade"], stored["body"]["bank"]
    # Attached.
    assert act(client, trade, stored["body"]).status_code == 200
    # Shown with its name.
    assert financing(client, trade)["costStatement"][bank] == {
        "fileId": stored["body"]["fileId"],
        "name": "statement.xlsx",
    }
    # Taken off.
    act(client, trade, stored["body"] | {"fileId": None})
    # Nothing shown.
    assert financing(client, trade)["costStatement"][bank] is None


def test_only_financing_viewers_see_the_statement(stored):
    """The Trade team sees no statement on the trade or in the mailbox and cannot open or upload one."""
    # Attached.
    act(stored["a"], stored["trade"], stored["body"])
    # Both kinds of user.
    trade_user, url = stored["trade_user"], f"/api/files/{stored['body']['fileId']}"
    # Treasury opens it, Trade does not.
    assert (stored["a"].get(url).status_code, trade_user.get(url).status_code) == (200, 404)
    # Not on the trade screen.
    assert set(financing(trade_user, stored["trade"])["costStatement"].values()) == {None}
    # Its row in the mailbox, for each.
    rows = [
        sum(mail["file"] == "statement.xlsx" for mail in client.get("/api/mails").json())
        for client in (stored["a"], trade_user)
    ]
    # Treasury only.
    assert rows == [1, 0]
    # No upload without the financing change right.
    assert upload_statement(trade_user, stored["trade"]).status_code == 403


def test_locked_after_submission(stored):
    """A submitted allocation keeps its statement as it is."""
    # Submitted.
    assert act(stored["a"], stored["trade"], {"type": "submitAllocation"}).status_code == 200
    # Refused.
    assert act(stored["a"], stored["trade"], stored["body"]).status_code == 409


def test_file_must_be_a_bank_file_of_the_trade(stored, make_user):
    """A policy copy, a file of another trade and a bad id are all refused as not found."""
    # A policy copy of the same trade: other roles can open it.
    policy = post_upload(
        client_for(make_user(Role.IMPORT_EXPORT)), "insurance_policy", "Policy", stored["trade"]
    )
    # A statement of another trade.
    other = upload_statement(stored["a"], Trade.objects.create(tc_reference="TST-OTHER"))
    # Each id.
    for file_id in (policy.json()["fileId"], other.json()["fileId"], "att-999999", "x"):
        # Refused.
        assert act(stored["a"], stored["trade"], stored["body"] | {"fileId": file_id}).status_code == 404


def test_statement_before_the_reply_does_not_block_it(stored):
    """A statement attached to a bank with no quote starts no quote, so the bank's reply is still used."""
    # Bank B with no quote.
    bank = str(stored["bank2"].pk)
    # On the allocation.
    act(stored["a"], stored["trade"], {"type": "setAllocation", "bank": bank, "qty": 100})
    # Its statement first.
    act(stored["a"], stored["trade"], stored["body"] | {"bank": bank})
    # No quote yet, the statement shown.
    block = financing(stored["a"], stored["trade"])
    # Both.
    assert block["quotes"][bank] is None and block["costStatement"][bank] is not None
