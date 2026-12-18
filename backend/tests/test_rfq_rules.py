"""Module: tests / RFQ wording, reference, thread, quantity and newest reply.
No wording is invented, each bank may have its own, the server puts a reference in every subject, and
the newest reply is kept even when its values are not used. Every value here is made up for testing.
Scope: SOW step 4; BRD S4-A03, S4-A04, S4-A06, S4-M01; defaults Q-S4-A04-1, Q-S4-A04-3, Q-S4-A06-2,
       Q-S4-M01-1
"""

from datetime import UTC, datetime, timedelta
from importlib import import_module

from django.apps import apps as registry

from apps.core.errors import UpstreamFailed
from apps.core.roles import Role
from apps.financing.models import BankAllocation
from apps.financing.quotes import on_bank_quote
from apps.mailbox import outbound
from apps.mailbox.models import OutboundEmail
from apps.masters.models import AppSetting, Bank
from tests.helpers import client_for
from tests.test_step_4 import (  # noqa: F401 - fixtures used by name
    BANK_MAIL,
    act,
    at_step_4,
    financing,
    reply,
    rfq_body,
    world,
)

# The two shared RFQ settings.
SHARED = ("rfq_subject_template", "rfq_body_template")


def send(world, bank: Bank, qty: int = 2500) -> OutboundEmail:  # noqa: F811 - plain argument
    """Purpose:  Put a bank on the allocation and send it the RFQ the screen drafted.
    Inputs:   world - the Step 4 world; bank - the bank; qty - its quantity in MT.
    Output:   the queued email.
    Errors:   AssertionError when the RFQ is refused.
    Security: test data only.
    Scope:    tooling
    """
    # Quantity.
    act(world["a"], world["trade"], {"type": "setAllocation", "bank": str(bank.pk), "qty": qty})
    # RFQ with the same subject for every bank.
    answer = act(world["a"], world["trade"], rfq_body(bank.rfq_email) | {"bank": str(bank.pk)})
    # Accepted.
    assert answer.status_code == 200, answer.json()
    # Its email.
    return OutboundEmail.objects.latest("pk")


def test_new_installation_has_no_rfq_wording(db):
    """The build invents no RFQ text: subject and body start empty (Q-S4-M01-1)."""
    # Both seeded settings.
    values = list(AppSetting.objects.filter(key__in=SHARED).values_list("value", flat=True))
    # There, and empty.
    assert values == ["", ""]


def test_migration_keeps_an_edited_text(db):
    """The clearing step empties only the seeded wording; a text an administrator saved stays."""
    # The migration and the seeded texts.
    step = import_module("apps.masters.migrations.0011_empty_rfq_wording_auto")
    # Seeded texts by key.
    seeded = {key: value for key, value, _note in step.SEEDED}
    # Subject edited, body still as seeded.
    AppSetting.objects.filter(key=SHARED[0]).update(value="Our own subject")
    # Seeded body back.
    AppSetting.objects.filter(key=SHARED[1]).update(value=seeded[SHARED[1]])
    # Run the step.
    step.clear_seeded(registry, None)
    # Stored texts.
    stored = dict(AppSetting.objects.filter(key__in=SHARED).values_list("key", "value"))
    # Edited text kept, seeded text gone.
    assert (stored[SHARED[0]], stored[SHARED[1]]) == ("Our own subject", "")


def test_rfq_refused_until_the_wording_is_there(at_step_4):  # noqa: F811 - fixture
    """With no RFQ text the send is refused and the message names what is missing (Q-S4-M01-1)."""
    # Subject only.
    AppSetting.objects.filter(key=SHARED[1]).update(value="")
    # Client, trade and bank.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], at_step_4["bank"]
    # Quantity.
    act(client, trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Refused.
    answer = act(client, trade, rfq_body(BANK_MAIL) | {"bank": str(bank.pk)})
    # Plain message naming the missing part only.
    assert answer.status_code == 409 and "the RFQ text" in answer.json()["detail"]
    # The subject is not missing.
    assert "the RFQ subject" not in answer.json()["detail"]
    # Nothing queued.
    assert not OutboundEmail.objects.exists()


def test_a_bank_can_have_its_own_rfq_text(at_step_4, make_user):  # noqa: F811 - fixture
    """An administrator saves a text for one bank; that bank uses it and the others the shared one."""
    # Administrator of the masters.
    admin = client_for(make_user(Role.FINANCE))
    # Two banks.
    own, other = at_step_4["bank"], at_step_4["bank2"]
    # Text for one bank, with a field the shared template offers.
    saved = admin.put(
        f"/api/templates/rfq_bank_{own.pk}",
        {"subject": "Quote for {contract_ref}", "body": "Dear team, please quote."},
        format="json",
    )
    # Named after its bank.
    assert (saved.status_code, saved.json()["name"]) == (200, "RFQ to Test Bank A")
    # Template in use per bank, as the screens read it.
    used = {row["id"]: row["rfqTemplateId"] for row in admin.get("/api/masters").json()["banks"]}
    # Own and shared.
    assert (used[str(own.pk)], used[str(other.pk)]) == (f"rfq_bank_{own.pk}", "rfq")
    # No template for a bank that does not exist.
    assert admin.put("/api/templates/rfq_bank_999999", {}, format="json").status_code == 404


def test_own_text_is_enough_to_send(at_step_4):  # noqa: F811 - fixture
    """A bank with its own text gets its RFQ while the shared text is still empty."""
    # Shared text empty.
    AppSetting.objects.filter(key__in=SHARED).update(value="")
    # The bank.
    bank = at_step_4["bank"]
    # Its own text.
    for ending in ("_subject_template", "_body_template"):
        # One setting per part.
        AppSetting.objects.create(key=f"rfq_bank_{bank.pk}{ending}", value="Quote")
    # In use.
    Bank.objects.filter(pk=bank.pk).update(rfq_template=f"rfq_bank_{bank.pk}")
    # Sent.
    assert send(at_step_4, bank).status == "queued"


def test_server_puts_a_reference_in_every_subject(at_step_4):  # noqa: F811 - fixture
    """Two banks that get the same drafted subject never share one on the sent email (Q-S4-A04-1)."""
    # Second bank ready for RFQs.
    Bank.objects.filter(pk=at_step_4["bank2"].pk).update(rfq_email="rfq@bank-b.example")
    # Fresh row.
    bank2 = Bank.objects.get(pk=at_step_4["bank2"].pk)
    # One RFQ each.
    first, second = send(at_step_4, at_step_4["bank"]), send(at_step_4, bank2)
    # The line of the first bank.
    line = BankAllocation.objects.get(bank=at_step_4["bank"])
    # Its reference: trade, bank and request.
    reference = f"[RFQ-{line.request.trade_id}-{line.bank_id}-{line.request_id}]"
    # Added after the user's words.
    assert first.subject == f"RFQ TST-SC-9 {reference}"
    # Not shared.
    assert first.subject != second.subject
    # A reply to the second RFQ is matched to the second bank only.
    mail = reply(f"RE: {second.subject}", {"funding_code": "FC-2"})
    # Sent by the second bank.
    mail.email.sender = "desk@bank-b.example"
    # Stored.
    assert on_bank_quote(mail) is not None
    # On the second bank's line.
    assert BankAllocation.objects.get(quote__funding_code="FC-2").bank == bank2


def test_reply_is_matched_by_the_thread_first(at_step_4, monkeypatch, tmp_path, settings):  # noqa: F811
    """The conversation id the mail client gives is stored, and a reply in it needs no reference."""
    # Local files.
    settings.MEDIA_ROOT = tmp_path
    # A mail client that names the conversation of what it sent.
    fake = type("Mail", (), {"send": lambda self, mail: "conv-1"})()
    # In place of the real one.
    monkeypatch.setattr(outbound, "mail_client", lambda: fake)
    # Sent RFQ.
    email = send(at_step_4, at_step_4["bank"])
    # The send job.
    assert outbound.send_job(email.pk) == "sent"
    # A reply whose subject names nothing.
    mail = reply("Our terms", {"funding_code": "FC-T"})
    # In the same conversation.
    mail.email.conversation_id = "conv-1"
    # Saved.
    mail.email.save()
    # Matched.
    assert on_bank_quote(mail) == BankAllocation.objects.get().request


def test_failed_rfq_says_why(at_step_4, monkeypatch):  # noqa: F811 - fixture
    """A failed RFQ is marked failed with a reason a user can read."""

    def refuse_mail(_self, _mail):
        """Purpose:  A mail client that cannot send.
        Inputs:   _mail - unused.
        Output:   never returns.
        Errors:   UpstreamFailed always.
        Security: none.
        Scope:    tooling
        """
        # As the Graph adapter does.
        raise UpstreamFailed(code="GRAPH_SEND_FAILED", message="The mailbox could not send the email.")

    # In place of the real one.
    monkeypatch.setattr(outbound, "mail_client", type("Mail", (), {"send": refuse_mail}))
    # RFQ.
    email = send(at_step_4, at_step_4["bank"])
    # The send job.
    outbound.send_job(email.pk)
    # Fresh row.
    email.refresh_from_db()
    # Failed with the plain reason.
    assert (email.status, email.failure_reason) == ("failed", "The mailbox could not send the email.")


def test_newest_reply_is_kept_beside_typed_values(at_step_4):  # noqa: F811 - fixture
    """A reply after Treasury typed a quote keeps the typed values and still shows as received."""
    # Client, trade and bank.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], at_step_4["bank"]
    # RFQ sent, then a quote typed from a phone call.
    email = send(at_step_4, bank)
    # Typed.
    act(client, trade, {"type": "editQuote", "bank": str(bank.pk), "key": "fundingCode", "value": "FC-TYPED"})
    # The bank replies.
    mail = reply(f"RE: {email.subject}", {"funding_code": "FC-MAIL"})
    # Values not used.
    on_bank_quote(mail)
    # Screen block.
    block = financing(client, trade)
    # Typed value kept, reply shown.
    assert (
        block["quotes"][str(bank.pk)]["fundingCode"],
        block["rfq"][str(bank.pk)],
        block["replyMail"][str(bank.pk)],
    ) == ("FC-TYPED", "received", f"in-{mail.email_id}")
    # Time of that reply.
    assert block["replyAt"][str(bank.pk)] is not None


def test_reply_to_an_older_rfq_is_not_received(at_step_4):  # noqa: F811 - fixture
    """After the RFQ is sent again, the old reply no longer counts as the answer (Q-S4-A04-3)."""
    # Client, trade and bank.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], at_step_4["bank"]
    # RFQ and its reply.
    first = send(at_step_4, bank)
    # Matched by reference.
    on_bank_quote(reply(f"RE: {first.subject}", {"funding_code": "FC-1"}))
    # Received.
    assert financing(client, trade)["rfq"][str(bank.pk)] == "received"
    # Sent again a little later.
    again = send(at_step_4, bank)
    # Clock moved on.
    OutboundEmail.objects.filter(pk=again.pk).update(sent_at=datetime.now(UTC) + timedelta(minutes=5))
    # Waiting for a new reply.
    assert financing(client, trade)["rfq"][str(bank.pk)] == "sent"


def test_quantity_changed_compares_with_the_rfq(at_step_4):  # noqa: F811 - fixture
    """A split changed between RFQ and reply is marked, until Treasury retypes the quote (Q-S4-A06-2)."""
    # Client, trade and bank.
    client, trade, bank = at_step_4["a"], at_step_4["trade"], at_step_4["bank"]
    # RFQ for 2,500 MT.
    email = send(at_step_4, bank)
    # Split changed before the bank answers.
    act(client, trade, {"type": "setAllocation", "bank": str(bank.pk), "qty": 5000})
    # Reply for the RFQ's quantity.
    on_bank_quote(reply(f"RE: {email.subject}", {"funding_code": "FC-1"}))
    # Screen block.
    block = financing(client, trade)
    # Marked, with the quantity asked for.
    assert (block["quotes"][str(bank.pk)]["qtyChanged"], block["rfqQty"][str(bank.pk)]) == (True, 2500)
    # The same code typed again confirms the quote for the new quantity.
    body = {"type": "editQuote", "bank": str(bank.pk), "key": "fundingCode", "value": "FC-1"}
    # No longer marked.
    assert act(client, trade, body).json()["financing"]["quotes"][str(bank.pk)]["qtyChanged"] is False
