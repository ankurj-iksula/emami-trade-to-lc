"""Module: trades / trade, confirmation, contract and reconciliation tables.
The trade is the spine every later step links to. Its key values are copied from the confirmed
Trade Confirmation and then from the confirmed Sales Contract.
Scope: SOW step 1 (Trade Confirmation), step 2 (Sales Contract, TC vs SC reconciliation)
"""

from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.masters.models import Commodity, Supplier


class Stage(models.TextChoices):
    """Lifecycle stage of a trade, used by the pipeline view and MIS filters."""

    # Step 1.
    CONFIRMATION = "confirmation", "Trade Confirmation"
    # Step 2.
    CONTRACT = "contract", "Sales Contract"
    # Step 3.
    VESSEL = "vessel", "Vessel Nomination"
    # Step 4.
    FINANCING = "financing", "Financing"
    # Step 5.
    LC = "lc", "LC Application"
    # All LCs sent.
    COMPLETED = "completed", "Completed"


class Trade(TrackedModel):
    """One trade from confirmation to LC; holds the confirmed commercial values."""

    # Broker's Trade Confirmation reference.
    tc_reference = models.CharField(max_length=80, blank=True, db_index=True)
    # Seller's Sales Contract number.
    contract_reference = models.CharField(max_length=80, blank=True, db_index=True)
    # Seller, from the supplier master.
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.PROTECT, related_name="trades"
    )
    # Seller name as written in the document, kept when no master row matches yet.
    seller_name = models.CharField(max_length=200, blank=True)
    # Broker name.
    broker_name = models.CharField(max_length=200, blank=True)
    # Commodity as the document writes it.
    commodity = models.CharField(max_length=200, blank=True)
    # Matching Commodity Master record, chosen by the user in Step 1.
    commodity_master = models.ForeignKey(
        Commodity, null=True, blank=True, on_delete=models.PROTECT, related_name="trades"
    )
    # Contract quantity in metric tonnes.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # Quantity tolerance, for example "2% seller's option".
    tolerance = models.CharField(max_length=80, blank=True)
    # Price per metric tonne.
    price_per_mt = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    # Price currency.
    currency = models.CharField(max_length=3, default="USD")
    # Delivery basis, for example CNF Kandla.
    basis = models.CharField(max_length=120, blank=True)
    # Origin country.
    origin = models.CharField(max_length=120, blank=True)
    # Load port.
    load_port = models.CharField(max_length=200, blank=True)
    # Discharge port (destination).
    discharge_port = models.CharField(max_length=200, blank=True)
    # First day of the shipment window.
    shipment_from = models.DateField(null=True, blank=True)
    # Last day of the shipment window.
    shipment_to = models.DateField(null=True, blank=True)
    # Payment terms, for example 100% LC at sight.
    payment_terms = models.CharField(max_length=200, blank=True)
    # Quality specification.
    quality_spec = models.CharField(max_length=200, blank=True)
    # Where the trade is in its life.
    stage = models.CharField(max_length=12, choices=Stage.choices, default=Stage.CONFIRMATION, db_index=True)
    # Approval note per step number ("1" to "5"), shown on the trade screen.
    step_notes = models.JSONField(default=dict, blank=True)
    # User who owns the trade now; empty until someone takes it.
    owner = models.ForeignKey(
        "auth.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_trades"
    )

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "trades_trade"
        # Newest first.
        ordering = ["-created_at"]

    def __str__(self) -> str:
        """Purpose:  Show the trade by its best known reference.
        Inputs:   none.
        Output:   contract reference, else TC reference, else the row id.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 1-2
        """
        # Contract number is the business key once it exists.
        return self.contract_reference or self.tc_reference or f"Trade {self.pk}"


class ReviewStatus(models.TextChoices):
    """Review states shared by the confirmation and the contract."""

    # Waiting for the Trade team.
    PENDING = "pending", "Pending review"
    # Confirmed or approved by the Trade team.
    CONFIRMED = "confirmed", "Confirmed"
    # Rejected by the Trade team.
    REJECTED = "rejected", "Rejected"


class TradeConfirmation(TrackedModel):
    """Step 1: the broker's Trade Confirmation for one trade."""

    # Trade it confirms.
    trade = models.OneToOneField(Trade, on_delete=models.CASCADE, related_name="confirmation")
    # Fields read from the email or PDF.
    extraction = models.ForeignKey(Extraction, null=True, blank=True, on_delete=models.PROTECT)
    # Review state.
    status = models.CharField(max_length=10, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "trades_confirmation"


class SalesContract(TrackedModel):
    """Step 2: the seller's Sales Contract for one trade."""

    # How the contract arrived.
    class Source(models.TextChoices):
        """Linked to a confirmation, or uploaded by hand with no confirmation."""

        # Default flow: compared with the Trade Confirmation.
        LINKED = "linked", "Linked to Trade Confirmation"
        # No confirmation: line-by-line validation only.
        MANUAL = "manual", "Manual upload, no Trade Confirmation"

    # Trade it belongs to.
    trade = models.OneToOneField(Trade, on_delete=models.CASCADE, related_name="contract")
    # Fields read from the contract.
    extraction = models.ForeignKey(Extraction, null=True, blank=True, on_delete=models.PROTECT)
    # Arrival flow.
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.LINKED)
    # Review state.
    status = models.CharField(max_length=10, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "trades_sales_contract"


class ReconciliationLine(models.Model):
    """One field compared between the Trade Confirmation and the Sales Contract."""

    # Comparison outcomes shown on screen.
    class Outcome(models.TextChoices):
        """Result of comparing one field."""

        # Same meaning in both.
        MATCH = "match", "Matched"
        # Different values; needs a decision.
        VARIANCE = "variance", "Variance"
        # Only in the contract.
        NEW = "new", "New in contract"
        # Only in the confirmation.
        MISSING = "missing", "Missing in contract"
        # Two reference numbers; shown, no decision needed.
        INFO = "info", "For information"

    # Contract compared.
    contract = models.ForeignKey(SalesContract, on_delete=models.CASCADE, related_name="reconciliation")
    # Field key, for example quantity.
    key = models.CharField(max_length=64)
    # Label shown on screen.
    label = models.CharField(max_length=120)
    # Value in the confirmation.
    tc_value = models.TextField(blank=True)
    # Value in the contract.
    sc_value = models.TextField(blank=True)
    # Comparison result.
    outcome = models.CharField(max_length=8, choices=Outcome.choices)
    # Short reason, for example "origin differs".
    note = models.CharField(max_length=300, blank=True)
    # The user's decision: accepted (with a reason) or rejected; empty until decided (default Q4).
    decision = models.CharField(max_length=8, blank=True)
    # The user's reason for the decision.
    decision_note = models.CharField(max_length=300, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "trades_reconciliation_line"
        # One line per field per contract.
        constraints = [models.UniqueConstraint(fields=["contract", "key"], name="trades_recon_key_unique")]
