"""Module: tests / upload kinds the screens send.
A Q88 uploaded by hand on a trade is read as a vessel nomination and linked to that trade. An
insurance policy copy is kept for its trade without reading, needs a trade, and is served to users
who may view that trade. Values are made up.
Scope: D12, D13; BRD S3-W03, S5-D08
"""

from apps.core.roles import Role
from apps.mailbox.files import attachment_trade
from apps.mailbox.models import Attachment
from apps.vessels.models import VesselNomination
from tests.conftest import DATA
from tests.helpers import client_for
from tests.test_mailbox_api import word_upload


def post_upload(client, kind: str, text: str, trade=None):
    """Purpose:  Upload one made-up Word file of a kind, for a trade or none.
    Inputs:   client - API client; kind - kind the screen sends; text - file text; trade - Trade or None.
    Output:   the response.
    Errors:   none.
    Security: test data only.
    Scope:    tooling
    """
    # Form fields.
    form = {"file": word_upload(f"{kind}.docx", text), "kind": kind}
    # Trade when given.
    if trade is not None:
        # Trade id.
        form["trade"] = str(trade.pk)
    # Upload.
    return client.post("/api/uploads", form, format="multipart")


def test_q88_upload_is_read_as_a_nomination_of_the_trade(api, new_trade):
    """A Q88 uploaded on a trade becomes that trade's nomination, linked as a user's choice."""
    # Upload.
    answer = post_upload(
        api[0], "q88", (DATA / "vessel_nomination.txt").read_text(encoding="utf-8"), new_trade
    )
    # Read as a nomination of the chosen trade.
    assert (
        answer.status_code == 201
        and answer.json()["type"] == "vn"
        and answer.json()["trade"] == str(new_trade.pk)
    )
    # Linked and confirmed.
    assert VesselNomination.objects.filter(trade=new_trade, link_confirmed=True).exists()


def test_policy_copy_is_kept_for_its_trade(api, new_trade):
    """A policy copy needs a trade, is stored unread for it, and is served to its viewers."""
    # Without a trade it is refused.
    assert post_upload(api[0], "insurance_policy", "Policy").status_code == 422
    # With a trade it is kept.
    answer = post_upload(api[0], "insurance_policy", "Policy", new_trade)
    # File id for the LC pack.
    file_id = answer.json()["fileId"]
    # Stored for the trade.
    assert (
        answer.status_code == 201 and attachment_trade(Attachment.objects.get(pk=file_id[4:])) == new_trade.pk
    )
    # Served to a user who may view the trade.
    assert api[0].get(f"/api/files/{file_id}").status_code == 200


def test_policy_copy_needs_the_lc_change_right(make_user, new_trade):
    """Treasury cannot upload a policy copy (Step 5 change right)."""
    # Refused.
    assert (
        post_upload(client_for(make_user(Role.TREASURY)), "insurance_policy", "Policy", new_trade).status_code
        == 403
    )
