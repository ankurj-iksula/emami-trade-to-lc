"""Module: lc / signed-in walk, the LC pack.
Makes a made-up trade at Step 5 with one released LC line, then takes its LC pack through the API as
the screens do: fill the fields, make the Word and PDF files, submit, approve by a second user, give
to the bank and record the LC number. Runs only inside the walk's sandbox, so nothing stays.
Scope: infra; SOW step 5; decisions D34, D36; default Q10
"""

import io
from datetime import timedelta
from decimal import Decimal
from http import HTTPStatus

from django.core.files.base import ContentFile
from django.utils import timezone
from docx import Document

from apps.core.providers import file_store
from apps.core.selfcheck import CheckFailed
from apps.core.walk import Browser, body_of
from apps.financing.models import FundingQuote
from apps.financing.parts import new_part
from apps.financing.terms import terms_of
from apps.mailbox.models import Attachment
from apps.masters.models import AppSetting, Bank, BankTemplate, Supplier
from apps.plan.hooks import run_settled
from apps.plan.models import LCLine
from apps.trades.models import Stage, Trade
from apps.vessels.models import VesselNomination

# Text of the made-up bank form, with the placeholders a real form uses.
FORM_TEXT = "LC for {{ contractNo }}: {{ amount }} ({{ amountWords }}) on {{ vesselName }}"
# Made-up contract number; the bank form shows it.
CONTRACT = "SELF-CHECK-1"


def word_file(text: str) -> bytes:
    """Purpose:  A one-line Word file.
    Inputs:   text - the line.
    Output:   the file bytes.
    Errors:   none.
    Security: made-up text only.
    Scope:    infra
    """
    # New document.
    document = Document()
    # One line.
    document.add_paragraph(text)
    # Into memory.
    out = io.BytesIO()
    # Saved.
    document.save(out)
    # Bytes.
    return out.getvalue()


def made_up_bank() -> Bank:
    """Purpose:  A made-up bank with one Word form.
    Inputs:   none.
    Output:   the bank.
    Errors:   none.
    Security: an .example address, so nothing could reach a real bank.
    Scope:    infra
    """
    # Bank row.
    bank = Bank.objects.create(name="Self-check Bank", swift_code="TESTXX22", rfq_email="lc@bank.example")
    # Its form.
    BankTemplate.objects.create(
        bank=bank,
        document_name="LC application form",
        template_file=ContentFile(word_file(FORM_TEXT), "f.docx"),
    )
    # The bank.
    return bank


def made_up_trade() -> Trade:
    """Purpose:  A made-up trade at Step 5 with an approved vessel.
    Inputs:   none.
    Output:   the trade.
    Errors:   none.
    Security: made-up values only.
    Scope:    infra
    """
    # Supplier with a documents list and a conditions list.
    supplier = Supplier.objects.create(
        name="Self-check Seller", documents_46a="Invoice", conditions_47a="None"
    )
    # Applicant of the LC.
    AppSetting.objects.update_or_create(key="lc_applicant", defaults={"value": "Self-check Buyer"})
    # The trade.
    trade = Trade.objects.create(
        stage=Stage.LC, supplier=supplier, seller_name=supplier.name, contract_reference=CONTRACT,
        commodity="Test oil", quantity_mt=Decimal("1000"), price_per_mt=Decimal("1000"), tolerance="+/- 2%",
        load_port="Port A", discharge_port="Port B", shipment_to=timezone.localdate() + timedelta(days=60),
    )  # fmt: skip
    # Its vessel.
    VesselNomination.objects.create(
        trade=trade, vessel_name="MT SELF CHECK", imo_number="1234567", status="approved"
    )
    # The trade.
    return trade


def released_line(trade: Trade, bank: Bank, finance) -> LCLine:
    """Purpose:  One LC line of the trade that finance released, with its LC draft.
    Inputs:   trade; bank; finance - the made-up Finance user.
    Output:   the line.
    Errors:   none.
    Security: made-up values only.
    Scope:    infra; D34
    """
    # The line.
    line = LCLine.objects.create(
        trade=trade,
        bank=bank,
        quantity_mt=1000,
        lc_date=timezone.localdate(),
        payment_kind="usance",
        payment_days=180,
    )
    # Its quote with the go-ahead of finance.
    FundingQuote.objects.create(
        line=line, received_at=timezone.now(), parts={"conf": new_part("Confirm Bank", "0.45%")},
        valid_until=timezone.localdate() + timedelta(days=365), funding_code="FC1",
        go_ahead_by=finance, go_ahead_at=timezone.now(), go_ahead_terms=terms_of(line),
    )  # fmt: skip
    # Read again, so that the quote is known; the draft comes by itself.
    run_settled(LCLine.objects.get(pk=line.pk), finance)
    # Step 4 is done.
    Trade.objects.filter(pk=trade.pk).update(stage=Stage.LC)
    # The line.
    return line


def empty_fields(pack: dict) -> list[str]:
    """Purpose:  The required fields of a pack that are still empty, the expiry date left out.
    Inputs:   pack - the pack in a TradeDetail answer.
    Output:   their keys, sorted.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Required and empty.
    keys = {field["key"] for field in pack["swift"] if field["required"] and not field["value"]}
    # The expiry date is a declaration.
    return sorted(keys - {"expiry"})


def downloaded(browser: Browser, file_id: str | None, start: bytes) -> bool:
    """Purpose:  Download one file of a pack as the screen does, and check how it starts.
    Inputs:   browser - signed in; file_id - the file id, or None; start - the first bytes of its kind.
    Output:   True when the file came back and is of its kind.
    Errors:   none.
    Security: the file is read through the API, with its access check.
    Scope:    infra
    """
    # Not made.
    if not file_id:
        # Missing.
        return False
    # Downloaded.
    answer = browser.get(f"/api/files/{file_id}")
    # Served and of its kind.
    return answer.status_code == HTTPStatus.OK and body_of(answer).startswith(start)


class PackWalk:
    """The LC pack of one made-up line, driven through the API."""

    def __init__(self, preparer: Browser, approver: Browser, line: LCLine) -> None:
        """Purpose:  Keep the two users and the line.
        Inputs:   preparer, approver - signed-in browsers of two Trade users; line - the released line.
        Output:   none.
        Errors:   none.
        Security: OWASP A04 - two users, so the four-eyes rule is walked too.
        Scope:    infra; Q10
        """
        # Users.
        self.preparer, self.approver = preparer, approver
        # The line and its trade.
        self.line, self.path = line, f"/api/trades/{line.trade_id}"

    def act(self, browser: Browser, body: dict) -> dict:
        """Purpose:  Send one command that must succeed.
        Inputs:   browser - who sends it; body - the command without its line.
        Output:   the pack of the line after the command.
        Errors:   CheckFailed naming the command when it is refused.
        Security: none.
        Scope:    infra
        """
        # The line and its bank.
        answer = browser.post(
            f"{self.path}/actions", body | {"line": str(self.line.pk), "bank": str(self.line.bank_id)}
        )
        # Refused.
        if answer.status_code != HTTPStatus.OK:
            # Plain reason.
            raise CheckFailed(code="PACK_STEP", message=f"LC pack: {body['type']} gave {answer.status_code}")
        # The pack of the line.
        return self.pack_in(answer.json())

    def pack_in(self, detail: dict) -> dict:
        """Purpose:  The pack of the line in a TradeDetail answer.
        Inputs:   detail - the TradeDetail.
        Output:   the pack.
        Errors:   CheckFailed when the line has no pack.
        Security: none.
        Scope:    infra
        """
        # By bank.
        found = [item for item in detail.get("packs", []) if item.get("bank") == str(self.line.bank_id)]
        # The draft should be there by itself.
        if not found:
            # Plain reason.
            raise CheckFailed(code="PACK_MISSING", message="LC pack: the released line has no LC draft")
        # The pack.
        return found[0]

    def fill(self) -> None:
        """Purpose:  Type made-up text into each empty required field, and set the declarations.
        Inputs:   none.
        Output:   none.
        Errors:   CheckFailed as act.
        Security: made-up values only.
        Scope:    infra
        """
        # Current pack.
        current = self.pack_in(self.preparer.get(self.path).json())
        # Each empty required field.
        for key in empty_fields(current):
            # Made-up text.
            self.act(self.preparer, {"type": "editSwift", "key": key, "value": "Test"})
        # Each declaration.
        for key, value in self.declarations().items():
            # Set.
            self.act(self.preparer, {"type": "setDeclaration", "key": key, "value": value})

    def declarations(self) -> dict:
        """Purpose:  The declarations of the pack, with a stored made-up insurance policy.
        Inputs:   none.
        Output:   declaration key to value.
        Errors:   none.
        Security: the policy file stays in the sandbox folder.
        Scope:    infra
        """
        # A stored policy copy of this trade.
        path = file_store().save(f"self-check/{self.line.trade_id}", "policy.pdf", b"%PDF-1.4 self-check")
        # Its record.
        policy = Attachment.objects.create(
            filename="policy.pdf", blob_path=path, sha256="0", trade_id=self.line.trade_id
        )
        # Values as the screen sends them.
        expiry = (timezone.localdate() + timedelta(days=90)).isoformat()
        # All of them.
        return {
            "fema": True,
            "ogl": "OGL",
            "insuranceValue": 1100000,
            "expiry": expiry,
            "policyFileId": f"att-{policy.pk}",
        }

    def files(self) -> str:
        """Purpose:  Make the Word and PDF files and download both as the screen does.
        Inputs:   none.
        Output:   what was made.
        Errors:   CheckFailed when a file is missing or wrong.
        Security: files are read through the API, with its access check.
        Scope:    infra; default Q-S5-M05-1
        """
        # Made.
        doc = self.act(self.preparer, {"type": "generatePack"})["docs"][0]
        # Both files.
        for name, key, start in (("Word", "wordFileId", b"PK"), ("PDF", "pdfFileId", b"%PDF")):
            # Missing or wrong.
            if not downloaded(self.preparer, doc.get(key), start):
                # Plain reason.
                raise CheckFailed(code="PACK_FILE", message=f"LC pack: the {name} file was not made")
        # Done.
        return "Word and PDF made"

    def finish(self) -> str:
        """Purpose:  Submit, approve by the second user, give to the bank and record the LC number.
        Inputs:   none.
        Output:   what was done.
        Errors:   CheckFailed as act, or when the trade does not close.
        Security: OWASP A04 - the approval comes from the second user (Q10).
        Scope:    infra; D36
        """
        # Today, as the screen sends it.
        today = timezone.localdate().isoformat()
        # Submitted by the preparer.
        self.act(self.preparer, {"type": "submitPack"})
        # Approved by the second user.
        self.act(self.approver, {"type": "approvePack"})
        # Signed and given to the bank today.
        self.act(self.preparer, {"type": "giveToBank", "date": today})
        # The bank's LC number.
        self.act(self.preparer, {"type": "recordLc", "lcNo": "SELFCHECK1", "issuedOn": today})
        # The last LC closes the trade.
        if Trade.objects.get(pk=self.line.trade_id).stage != Stage.COMPLETED:
            # Plain reason.
            raise CheckFailed(code="PACK_OPEN", message="LC pack: the trade did not close after its LC")
        # Done.
        return "approved by a second user, LC recorded"
