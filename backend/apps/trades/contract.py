"""Module: trades / Step 2 Sales Contract.
What only Step 2 knows: link a contract to its trade, compare it with the Trade Confirmation, let
the user decide every difference (or review every line of a contract with no TC), and copy the
contract values onto the trade on approval. Commands go through the command engine, moves through
the step engine and line changes through the review engine (ADR-001).
Scope: SOW step 2, BRD S2-A01..S2-A05; defaults Q3, Q4, Q5 in docs/OPEN_QUESTIONS.md
"""

from apps.core.audit import Change, record_action
from apps.core.engines.commands import Command, fixed_area, refuse, register
from apps.core.errors import NotFound, ValidationFailed
from apps.core.roles import Area
from apps.extraction import review
from apps.extraction.models import Extraction
from apps.trades import commodity_choice, contract_keys, fields, links, revision, steps
from apps.trades.apply import apply_values
from apps.trades.detail import register_section
from apps.trades.models import ReconciliationLine, ReviewStatus, SalesContract, Stage, Trade
from apps.trades.reconcile import compare
from apps.trades.shipment import split_period

# Outcomes that need a user decision.
DECIDE = (
    ReconciliationLine.Outcome.VARIANCE,
    ReconciliationLine.Outcome.NEW,
    ReconciliationLine.Outcome.MISSING,
)
# Screen kind of each outcome.
KIND = {"match": "match", "variance": "var", "missing": "var", "new": "new"}
# Decisions a user may give.
DECISIONS = frozenset({"accepted", "rejected"})
# Decisions that need a reason: both (default Q4 and the frontend contract).
NEEDS_REASON = DECISIONS


def find_trade_for(extraction: Extraction) -> Trade | None:
    """Purpose:  Find the trade a new contract belongs to.
    Inputs:   extraction - the contract reading.
    Output:   the trade when exactly one fits, or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01; default Q3 (no guessing by seller or quantity)
    """
    # The email the contract came in, if any.
    email = extraction.email
    # Contract number as read.
    number = review.values_of(extraction).get("contractNo", "")
    # Number, subject and body.
    texts = [number, getattr(email, "subject", ""), getattr(email, "body_text", "")]
    # The contract number first, then the TC number.
    return links.trade_by_contract([number]) or links.trade_by_tc(texts)


def reconcile(contract: SalesContract, keep: bool = False) -> None:
    """Purpose:  Compare the contract with the trade's confirmation and store the lines.
    Inputs:   contract - the contract; keep - True to keep decisions on lines whose values are the same.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a decision never carries over to a changed value.
    Scope:    BRD S2-A02; defaults Q-S2-F01-1, Q-S2-M01-1
    """
    # TC values; the quantity is compared with its tolerance.
    tc_values = contract_keys.with_tolerance(tc_values_of(contract.trade))
    # Contract values with the joined shipment period and the tolerance.
    sc_values = contract_keys.with_tolerance(
        contract_keys.with_shipment(review.values_of(contract.extraction))
    )
    # Terms both documents have, under the contract keys, in comparison order.
    labels = contract_keys.compare_labels(review.labels_of(contract.extraction))
    # Only compared terms are kept; other contract terms are on the terms card.
    lines = compare(
        contract_keys.tc_as_contract(tc_values), {key: sc_values.get(key, "") for key in labels}, labels
    )
    # Decisions that still hold.
    decided = decisions_of(contract) if keep else {}
    # Replace earlier lines.
    contract.reconciliation.all().delete()
    # Store the lines.
    ReconciliationLine.objects.bulk_create(
        ReconciliationLine(
            contract=contract,
            **line.__dict__,
            **decided.get((line.key, line.tc_value, line.sc_value), {}),
        )
        for line in lines
    )


def tc_values_of(trade: Trade) -> dict[str, str]:
    """Purpose:  The usable values of the trade's confirmation.
    Inputs:   trade - the trade.
    Output:   key to value; empty for a contract-only trade.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A02
    """
    # Confirmation of the trade, if any.
    reading = getattr(getattr(trade, "confirmation", None), "extraction", None)
    # Its values.
    return review.values_of(reading) if reading else {}


def decisions_of(contract: SalesContract) -> dict[tuple, dict]:
    """Purpose:  The decisions made so far, by line and by the two values they were made on.
    Inputs:   contract - the contract.
    Output:   (key, TC value, contract value) to {"decision", "decision_note"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A03; default Q-S2-M01-1
    """
    # Decided lines only.
    return {
        (line.key, line.tc_value, line.sc_value): {
            "decision": line.decision,
            "decision_note": line.decision_note,
        }
        for line in contract.reconciliation.exclude(decision="")
    }


def field_changed(trade: Trade, _body: dict) -> None:
    """Purpose:  Compare again after a contract term was edited, put back or picked.
    Inputs:   trade; _body - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - the user never approves a comparison with old values.
    Scope:    default Q-S2-M01-1
    """
    # The trade's contract.
    contract = contract_of(trade)
    # A contract with no TC has nothing to compare.
    if contract is not None and contract.source == SalesContract.Source.LINKED:
        # Decisions on unchanged lines stay.
        reconcile(contract, keep=True)


def waits_unlinked(extraction: Extraction, trade: Trade | None) -> bool:
    """Purpose:  Say whether an emailed contract must wait in the unlinked list.
    Inputs:   extraction - the reading; trade - the trade found or chosen, or None.
    Output:   True for an email with no trade; a file uploaded by hand starts a contract-only trade.
    Errors:   none.
    Security: none.
    Scope:    default Q3 (else a user links it by hand from an unlinked list)
    """
    # Emails only.
    return trade is None and extraction.email is not None


def on_sales_contract(extraction: Extraction, trade: Trade | None = None) -> SalesContract | None:
    """Purpose:  Make the contract record for a new contract reading.
    Inputs:   extraction - the reading; trade - the trade chosen by a user on upload, or None.
    Output:   the contract, or None when it waits unlinked or is a possible revision.
    Errors:   none.
    Security: OWASP A09 - revisions are written to the trade's history, never applied silently.
    Scope:    BRD S2-A01, S2-A02; defaults Q3 and Q5
    """
    # A period on one line becomes a first and a last day.
    split_period(extraction)
    # Chosen or found trade.
    trade = trade or find_trade_for(extraction)
    # An emailed contract with no trade waits for a user.
    if waits_unlinked(extraction, trade):
        # In the unlinked list.
        return None
    # A contract is never replaced automatically, also not a rejected one.
    if trade is not None and contract_of(trade) is not None:
        # Held for the user's decision (default Q5).
        revision.hold(trade, "contract", extraction)
        # Nothing else changes.
        return None
    # Linked to a TC, or a contract-only trade at Step 2.
    return create_contract(extraction, trade)


def create_contract(extraction: Extraction, trade: Trade | None) -> SalesContract:
    """Purpose:  Store a new contract for a trade, or for a new contract-only trade.
    Inputs:   extraction - the reading; trade - the linked trade, or None.
    Output:   the contract.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01, S2-A02
    """
    # Linked to a TC, or a contract-only trade.
    source = SalesContract.Source.LINKED if trade else SalesContract.Source.MANUAL
    # A contract with no trade starts its own trade at Step 2.
    trade = trade or Trade.objects.create(stage=Stage.CONTRACT)
    # Contract row.
    contract = SalesContract.objects.create(trade=trade, extraction=extraction, source=source)
    # Lines for a linked contract.
    if source == SalesContract.Source.LINKED:
        # Compare now.
        reconcile(contract)
    # Audit the system action.
    record_action(None, "CONTRACT_RECEIVED", trade, f"Sales contract received ({source})")
    # New contract.
    return contract


def detach(extraction: Extraction, _user) -> None:
    """Purpose:  Take a contract off its trade before a user links it to another one.
    Inputs:   extraction - the contract reading; _user - unused.
    Output:   none.
    Errors:   InvalidTransition when the contract is approved.
    Security: OWASP A04 - an approved contract is never moved.
    Scope:    default Q3 (a user links it by hand)
    """
    # A waiting revision is simply released.
    holder = revision.holder_of(extraction)
    # Held on a trade.
    if holder is not None:
        # No longer waits there.
        revision.release(holder, extraction.pk)
    # The record made from this reading, if any.
    record = SalesContract.objects.select_related("trade").filter(extraction=extraction).first()
    # Nothing made.
    if record is None:
        # Done.
        return
    # Approved records do not move.
    if record.status == ReviewStatus.CONFIRMED:
        # Plain sentence.
        refuse(f"This contract is approved on trade {record.trade_id}. Reopen its step 2 first.")
    # History of the trade it leaves.
    record_action(None, "CONTRACT_UNLINKED", record.trade, "Sales contract taken off this trade")
    # The reading and its file stay; only the link record goes.
    record.delete()
    # A contract-only trade has nothing left without its contract.
    remove_empty(record.trade)


def remove_empty(trade: Trade) -> None:
    """Purpose:  Remove a contract-only trade whose contract was linked to another trade.
    Inputs:   trade - the trade the contract left.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - the removal is in the audit log.
    Scope:    default Q3 (no empty trade stays in the lists); decision D33
    """
    # A TC, a vessel or an LC line still needs the trade.
    if hasattr(trade, "confirmation") or trade.nominations.exists() or trade.lc_lines.exists():
        # Kept.
        return
    # History line before it goes.
    record_action(None, "TRADE_REMOVED", trade, f"Empty contract-only trade {trade.pk} removed")
    # Nothing is left on it.
    trade.delete()


def contract_of(trade: Trade) -> SalesContract | None:
    """Purpose:  The contract of a trade, if any.
    Inputs:   trade - the trade.
    Output:   the contract or None.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # One contract per trade.
    return getattr(trade, "contract", None)


def open_contract(trade: Trade) -> SalesContract:
    """Purpose:  The contract a Step 2 command is about, while Step 2 is open.
    Inputs:   trade - the trade.
    Output:   the contract.
    Errors:   InvalidTransition when Step 2 is closed; NotFound when there is no contract.
    Security: OWASP A04 - no change after approval.
    Scope:    SOW step 2
    """
    # Step 2 must be open.
    steps.must_be_open(trade, 2)
    # The contract.
    contract = contract_of(trade)
    # None yet.
    if contract is None:
        # Plain message.
        raise NotFound(code="CONTRACT_NOT_FOUND", message="No sales contract has arrived for this trade.")
    # Found.
    return contract


def open_field(trade: Trade, body: dict):
    """Purpose:  The contract field a field command is about, while Step 2 is open.
    Inputs:   trade; body - names "key".
    Output:   the ExtractedField.
    Errors:   InvalidTransition when Step 2 is not open; NotFound for no contract or field.
    Security: only this trade's own contract is found.
    Scope:    BRD S2-W05
    """
    # Field of the open contract's reading.
    return review.field_of(open_contract(trade).extraction, body["key"])


def refresh(trade: Trade) -> None:
    """Purpose:  Compare again after an accepted contract revision.
    Inputs:   trade.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    default Q5
    """
    # The contract now holding the new reading.
    contract = contract_of(trade)
    # Compare when there is one.
    if contract is not None and contract.extraction is not None:
        # New lines, no decisions.
        reconcile(contract)
    # With no TC the commodity is chosen here, and is chosen again.
    if is_contract_only(trade):
        # No choice; the caller saves the trade.
        commodity_choice.clear(trade)


def is_contract_only(trade: Trade) -> bool:
    """Purpose:  Say whether a trade started from a contract, with no trade confirmation.
    Inputs:   trade.
    Output:   True when its contract has no TC to compare with.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A01, S2-A03
    """
    # Source of its contract.
    return getattr(contract_of(trade), "source", "") == SalesContract.Source.MANUAL


def choose_commodity(trade: Trade, value, _body: dict) -> Change:
    """Purpose:  Store the Commodity Master record for a trade with no TC, while Step 2 is open.
    Inputs:   trade; value - the record's id, or "" to clear the choice; _body - unused.
    Output:   the Change for the audit trail.
    Errors:   InvalidTransition when Step 2 is closed or the choice belongs to Step 1; ValidationFailed
              for an unknown record.
    Security: OWASP A04 - no change after approval.
    Scope:    defaults Q-S1-F02-1, Q-S6-F04-1
    """
    # Step 2 is open and has a contract.
    review.ensure_open(open_contract(trade).extraction)
    # A trade with a TC has its choice in Step 1.
    if not is_contract_only(trade):
        # Plain sentence.
        refuse("Choose the commodity in Step 1 for a trade with a trade confirmation.")
    # Stored.
    return commodity_choice.choose(trade, value)


def decision_of(body: dict) -> tuple[str, str]:
    """Purpose:  Read and check the decision and reason of a decideVariance command.
    Inputs:   body - the command body.
    Output:   (decision or "", reason).
    Errors:   ValidationFailed for an unknown decision or a missing reason.
    Security: OWASP A03 - known decisions only.
    Scope:    BRD S2-A03; default Q4
    """
    # Decision ("" clears it) and reason.
    decision, note = str(body.get("decision") or ""), text_of(body.get("note"))
    # Known decisions only.
    if decision not in DECISIONS | {""}:
        # Plain message.
        raise ValidationFailed(code="DECISION_INVALID", message="Choose accept or reject.")
    # Every decision needs a reason.
    if decision in NEEDS_REASON and not note:
        # Plain message.
        raise ValidationFailed(code="REASON_REQUIRED", message="Give a reason for this decision.")
    # Checked pair.
    return decision, note


def text_of(value) -> str:
    """Purpose:  A short trimmed text from an optional body value.
    Inputs:   value - text or None.
    Output:   the text, at most 300 characters; "" for None.
    Errors:   none.
    Security: OWASP A03 - size limited to the stored column.
    Scope:    SOW step 2
    """
    # None reads as empty.
    return str(value or "").strip()[:300]


def decide_variance(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command decideVariance: accept (with a reason) or reject one difference, or clear it.
    Inputs:   trade; body {"field", "decision" (or null), "note"}; _user - unused.
    Output:   audit sentence.
    Errors:   ValidationFailed; NotFound.
    Security: see decision_of.
    Scope:    BRD S2-A03; default Q4
    """
    # Checked decision.
    decision, note = decision_of(body)
    # The line by its label.
    line = open_contract(trade).reconciliation.filter(outcome__in=DECIDE, label=str(body["field"])).first()
    # Missing line.
    if line is None:
        # Plain message.
        raise NotFound(code="LINE_NOT_FOUND", message="This difference was not found.")
    # Store it; clearing also clears the reason.
    line.decision, line.decision_note = decision, note if decision else ""
    # Save two columns.
    line.save(update_fields=["decision", "decision_note"])
    # Audit sentence.
    return f"{line.label}: {decision or 'decision cleared'} {note}".strip()


def set_line(trade: Trade, body: dict, _user) -> str:
    """Purpose:  Command setLine: approve, reject or edit one line of a contract with no TC.
    Inputs:   trade; body {"index", "state", optional "value"}; _user - unused.
    Output:   audit sentence.
    Errors:   from the review engine.
    Security: see the review engine.
    Scope:    BRD S2-A03 (manual contract review)
    """
    # Line of this trade's contract.
    field = review.field_at(open_contract(trade).extraction, body["index"])
    # Change through the engine.
    return review.set_line(field, body["state"], body.get("value"))


def approve_high(trade: Trade, _body: dict, _user) -> str:
    """Purpose:  Command approveHighConfidenceLines: approve every pending line read with high confidence.
    Inputs:   trade; _body, _user - unused.
    Output:   audit sentence with the count.
    Errors:   from open_contract and the review engine.
    Security: none.
    Scope:    BRD S2-A03
    """
    # Contract reading.
    reading = open_contract(trade).extraction
    # Closed readings do not change.
    review.ensure_open(reading)
    # One update.
    count = reading.fields.filter(review="pending", confidence__gte=review.high_threshold()).update(
        review="approved"
    )
    # Audit sentence.
    return f"Approved {count} high confidence lines"


def is_usable(contract: SalesContract | None) -> bool:
    """Purpose:  Say whether a trade's contract can be approved at all.
    Inputs:   contract - the trade's contract, or None.
    Output:   False when there is none or it was rejected.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A05
    """
    # Present and not rejected.
    return contract is not None and contract.status != ReviewStatus.REJECTED


def ready(trade: Trade) -> list[str]:
    """Purpose:  Reasons Step 2 cannot be approved yet.
    Inputs:   trade - the trade.
    Output:   reasons; empty when ready.
    Errors:   none.
    Security: OWASP A04 - nothing is approved with an open difference or line.
    Scope:    BRD S2-A04; default Q4
    """
    # The contract.
    contract = contract_of(trade)
    # None yet, or rejected.
    if not is_usable(contract):
        # Plain reason.
        return ["There is no sales contract to approve: none has arrived or it was rejected."]
    # Differences with no decision yet (accepted or rejected both count, default Q4).
    open_lines = contract.reconciliation.filter(outcome__in=DECIDE).exclude(decision__in=DECISIONS)
    # Dates worked out from a month that nobody confirmed.
    open_dates = contract.extraction.fields.filter(worked=True, review="pending").exists()
    # Every reason with its sentence.
    checks = (
        (open_lines.exists(), "Decide on every difference first."),
        (open_dates, "Confirm the shipment dates that were worked out from the month."),
    )
    # The ones that apply, and those of a contract with no TC.
    return [sentence for applies, sentence in checks if applies] + contract_only_reasons(trade)


def contract_only_reasons(trade: Trade) -> list[str]:
    """Purpose:  What is still open on a contract with no TC, where this is the only review.
    Inputs:   trade - the trade, with its contract.
    Output:   reasons; empty when ready, and for a trade with a TC.
    Errors:   none.
    Security: OWASP A04 - nothing is approved with an open line.
    Scope:    BRD S2-A03; default Q-S1-F02-1
    """
    # Its TC was reviewed in Step 1.
    if not is_contract_only(trade):
        # Nothing more.
        return []
    # Lines that are not approved or edited.
    open_lines = trade.contract.extraction.fields.filter(review__in=("pending", "rejected"))
    # First reason.
    reasons = ["Every contract line must be approved first."] if open_lines.exists() else []
    # And the record MIS groups by.
    chosen = trade.commodity_master_id is not None
    # Both.
    return reasons if chosen else [*reasons, "Choose the commodity from the commodity master."]


def approved(trade: Trade, user) -> None:
    """Purpose:  Hook: copy the contract values onto the trade and close the reading.
    Inputs:   trade; user - who approved.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A05
    """
    # Contract values win over TC values.
    values = review.values_of(trade.contract.extraction)
    # Onto the trade, renamed for the copier.
    apply_values(trade, tc_values_of(trade), contract_keys.trade_values(values))
    # Seller's contract number.
    trade.contract_reference = (values.get("contractNo") or trade.contract_reference)[:80]
    # Save every copied value.
    trade.save()
    # Close.
    set_state(trade, ReviewStatus.CONFIRMED, Extraction.Status.CONFIRMED, user)


def set_state(trade: Trade, status: str, reading_status: str, user) -> None:
    """Purpose:  Set the contract's status and its reading's status together.
    Inputs:   trade; status; reading_status; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # The contract, if any.
    contract = contract_of(trade)
    # Nothing to change.
    if contract is None:
        # Done.
        return
    # New status.
    contract.status = status
    # Save every copied value.
    contract.save(update_fields=["status", "updated_at"])
    # Reading follows.
    review.close(contract.extraction, reading_status, user)


def rejected(trade: Trade, _reason: str, user) -> None:
    """Purpose:  Hook: mark the contract and its reading rejected; the seller must send a corrected one.
    Inputs:   trade; _reason - kept in the audit row by the engine; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A04
    """
    # Both records.
    set_state(trade, ReviewStatus.REJECTED, Extraction.Status.REJECTED, user)


def reopened(trade: Trade, user) -> None:
    """Purpose:  Hook: open the contract and its reading for review again.
    Inputs:   trade; user.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A04
    """
    # A rejected contract stays rejected.
    if getattr(contract_of(trade), "status", ReviewStatus.REJECTED) == ReviewStatus.REJECTED:
        # Nothing to open.
        return
    # Both records.
    set_state(trade, ReviewStatus.PENDING, Extraction.Status.READY, user)


def tc_approved(trade: Trade, _user) -> None:
    """Purpose:  Hook on Step 1 approval: compare again a contract that arrived before the TC was checked.
    Inputs:   trade; _user - unused.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-A02
    """
    # The contract.
    contract = contract_of(trade)
    # Only an open linked contract.
    if contract and contract.status == ReviewStatus.PENDING and contract.source == "linked":
        # Compare with the checked TC values.
        reconcile(contract, keep=True)


def compare_rows(trade: Trade, _user) -> dict:
    """Purpose:  Sections compare, manualLines and manual of the trade screen.
    Inputs:   trade; _user - unused.
    Output:   {"compare", "manualLines", "manual", "noTc", "contractFields"}.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # The contract.
    contract = contract_of(trade)
    # Nothing yet.
    if contract is None or contract.extraction is None:
        # Empty sections.
        return {"compare": [], "manualLines": [], "manual": False, "noTc": False, "contractFields": []}
    # A contract with no TC is reviewed line by line.
    manual = contract.source == "manual"
    # Screen shapes.
    return {
        "compare": [row_view(line) for line in contract.reconciliation.all()],
        "manualLines": manual_lines(contract) if manual else [],
        "manual": manual,
        "noTc": manual,
        "contractFields": contract_fields(contract),
    }


def contract_fields(contract: SalesContract) -> list[dict]:
    """Purpose:  The contract terms card: every contract field in the TcField shape.
    Inputs:   contract - a contract with a reading.
    Output:   list of TcField dicts in screen order.
    Errors:   none.
    Security: none.
    Scope:    BRD S2-W05
    """
    # Threshold once.
    high = review.high_threshold()
    # Screen order.
    rows = [review.field_view(field, high) for field in contract.extraction.fields.all()]
    # With a TC the commodity is chosen in Step 1.
    if not is_contract_only(contract.trade):
        # Terms only.
        return rows
    # The commodity as the contract writes it.
    written = next((row["value"] for row in rows if row["key"] == "commodity"), "")
    # Terms, then the choice.
    return [*rows, commodity_choice.field_view(contract.trade, written)]


def manual_lines(contract: SalesContract) -> list[dict]:
    """Purpose:  The lines of a contract with no TC in the ManualLine shape.
    Inputs:   contract - a contract with a reading.
    Output:   list of ManualLine dicts in screen order.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2 (manual contract review)
    """
    # Screen order.
    return [review.line_view(field) for field in contract.extraction.fields.all()]


def row_view(line: ReconciliationLine) -> dict:
    """Purpose:  One comparison line in the CompareRow shape.
    Inputs:   line - the stored line.
    Output:   the CompareRow dict.
    Errors:   none.
    Security: none.
    Scope:    SOW step 2
    """
    # Screen shape.
    return {
        "field": line.label,
        "tc": line.tc_value,
        "contract": line.sc_value,
        "kind": KIND.get(line.outcome, "info"),
        "decision": line.decision or None,
        "note": line.decision_note or None,
        "why": line.note or None,
    }


def register_step() -> None:
    """Purpose:  Tell the engines about Step 2: its commands, rules and screen section.
    Inputs:   none.
    Output:   none.
    Errors:   ValueError on double registration.
    Security: none.
    Scope:    ADR-001
    """
    # Area of every Step 2 command.
    area = fixed_area(Area.SALES_CONTRACT)
    # Difference decisions.
    register(Command("decideVariance", area, decide_variance, ("field", "decision"), ("S2-A03",)))
    # Manual lines.
    register(Command("setLine", area, set_line, ("index", "state"), ("S2-A03",)))
    # Bulk approval.
    register(Command("approveHighConfidenceLines", area, approve_high, (), ("S2-A03",)))
    # Step rules.
    steps.RULES[2] = steps.StepRules(
        ready=ready, on_approved=[approved], on_rejected=rejected, on_reopened=[reopened]
    )
    # Compare again once the TC is checked.
    steps.RULES[1].on_approved.append(tc_approved)
    # Contract fields through the shared field commands.
    fields.register_doc(
        "contract",
        fields.ReviewedDoc(
            Area.SALES_CONTRACT, open_field, {commodity_choice.KEY: choose_commodity}, field_changed
        ),
    )
    # Compare again after an accepted revision.
    revision.REFRESH.setdefault("contract", []).append(refresh)
    # Screen section.
    register_section(compare_rows)
