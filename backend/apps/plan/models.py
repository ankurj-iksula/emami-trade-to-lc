"""Module: plan / tables of the LC plan.
Finance sends its LC plan as an Excel file by email. Every file is a version. Its rows are LC lines, a list
of its own that is not tied to a trade. A line can change until its LC application is given to the bank.
Scope: decisions D31, D32, D36; BRD S4-F01, S4-F02, S4-F10, S4-A01, S4-A02
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.masters.models import Bank, Commodity, Supplier
from apps.trades.models import Trade
from apps.vessels.models import VesselNomination


class PlanVersion(TrackedModel):
    """One Excel file of the LC plan; every version is kept."""

    class Status(models.TextChoices):
        """What the system did with the file."""

        # The newest plan that was read.
        IN_USE = "inUse", "In use"
        # A newer version is in use.
        REPLACED = "replaced", "Replaced"
        # A user must say once which column is which.
        NEEDS_COLUMNS = "needsColumns", "Waiting for its columns"
        # Not read, with the reason.
        NOT_USED = "notUsed", "Not used"

    # Version number in order of arrival.
    number = models.PositiveIntegerField(unique=True)
    # The email or upload it came with.
    extraction = models.OneToOneField(
        Extraction, null=True, blank=True, on_delete=models.PROTECT, related_name="plan_version"
    )
    # File name as received.
    filename = models.CharField(max_length=255, blank=True)
    # Stored path of the file; never sent to a screen.
    path = models.CharField(max_length=500, blank=True)
    # Hash of the file, to see the same file again.
    sha256 = models.CharField(max_length=64, blank=True)
    # Address or user it came from.
    sender = models.CharField(max_length=254, blank=True)
    # When it arrived.
    received_at = models.DateTimeField()
    # What happened to it.
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEEDS_COLUMNS)
    # Why it is not used.
    reason = models.CharField(max_length=300, blank=True)
    # LC lines read from it.
    line_count = models.PositiveIntegerField(default=0)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "plan_version"
        # Newest first.
        ordering = ["-number"]


class LCLine(TrackedModel):
    """One planned LC: the unit of the funding quote and of the LC application."""

    class Payment(models.TextChoices):
        """Payment types of the plan."""

        # Paid some days after the bill of lading.
        USANCE = "usance", "Usance"
        # Paid when the documents are presented.
        SIGHT = "sight", "LC at sight"
        # Cash against documents: no LC is opened.
        CAD = "cad", "CAD (no LC)"

    # Trade the line is linked to; empty until a user links it.
    trade = models.ForeignKey(
        Trade, null=True, blank=True, on_delete=models.SET_NULL, related_name="lc_lines"
    )
    # Vessel of the line, chosen by a user when the trade has several.
    nomination = models.ForeignKey(
        VesselNomination, null=True, blank=True, on_delete=models.SET_NULL, related_name="lc_lines"
    )
    # Number of the line in the file, when the file has one.
    reference = models.CharField(max_length=60, blank=True)
    # The LC must not go to the bank before this day.
    lc_date = models.DateField(null=True, blank=True)
    # Bank that opens the LC, and the name as written.
    bank = models.ForeignKey(Bank, null=True, blank=True, on_delete=models.PROTECT, related_name="lc_lines")
    # As written in the plan.
    bank_text = models.CharField(max_length=160, blank=True)
    # Supplier, and the name as written.
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.PROTECT, related_name="lc_lines"
    )
    # As written in the plan.
    supplier_text = models.CharField(max_length=200, blank=True)
    # Commodity, and the name as written.
    commodity = models.ForeignKey(
        Commodity, null=True, blank=True, on_delete=models.PROTECT, related_name="lc_lines"
    )
    # As written in the plan.
    commodity_text = models.CharField(max_length=200, blank=True)
    # Vessel as the plan names it.
    vessel_text = models.CharField(max_length=120, blank=True)
    # Quantity in metric tonnes.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # Price per metric tonne.
    rate = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    # Currency of the rate.
    currency = models.CharField(max_length=3, default="USD")
    # Payment type; empty when it could not be read.
    payment_kind = models.CharField(max_length=6, choices=Payment.choices, blank=True)
    # Usance days from the bill of lading.
    payment_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Newest version that has the line.
    version = models.ForeignKey(
        PlanVersion, null=True, blank=True, on_delete=models.PROTECT, related_name="lines"
    )
    # What the plan said last, as texts by column key.
    plan_values = models.JSONField(default=dict, blank=True)
    # Columns a person changed, as key: name of the person; the plan never overwrites these by itself.
    touched = models.JSONField(default=dict, blank=True)
    # Name of the person who changed the line last.
    changed_by = models.CharField(max_length=120, blank=True)
    # When finance was asked for the quote; empty when it must be asked (again).
    quote_asked_at = models.DateTimeField(null=True, blank=True)
    # Day the signed LC application was given to the bank; the line is locked from then on.
    given_on = models.DateField(null=True, blank=True)
    # Who recorded it.
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # True once a user removed a line that is no longer in the plan; it is kept for the record.
    removed = models.BooleanField(default=False, db_index=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "plan_lc_line"
        # Plan order: LC date, then oldest first.
        ordering = ["lc_date", "pk"]

    def __str__(self) -> str:
        """Purpose:  Show the line by its number.
        Inputs:   none.
        Output:   for example "LC-12".
        Errors:   none.
        Security: none.
        Scope:    decision D31
        """
        # The name used on the screens.
        return f"LC-{self.pk}"


class PlanChange(TrackedModel):
    """One difference between a new version and the lines, with its result or its open question."""

    class Question(models.TextChoices):
        """The only cases where a person decides."""

        # A person changed the same value before.
        CONFLICT = "conflict", "Changed by a person"
        # The value was read with low confidence.
        LOW = "lowConfidence", "Low confidence"
        # The line is not in the new plan.
        MISSING = "missing", "Missing in the plan"

    # Version that brought it.
    version = models.ForeignKey(PlanVersion, on_delete=models.CASCADE, related_name="changes")
    # Line it is about.
    line = models.ForeignKey(LCLine, on_delete=models.CASCADE, related_name="plan_changes")
    # Column key; empty for a whole line.
    key = models.CharField(max_length=12, blank=True)
    # Value before and in the new plan, as shown.
    before = models.CharField(max_length=200, blank=True)
    # In the new plan.
    after = models.CharField(max_length=200, blank=True)
    # The new value as changeLine takes it.
    value = models.JSONField(null=True, blank=True)
    # Reading confidence, 0 to 100.
    confidence = models.PositiveSmallIntegerField(default=100)
    # Why a person decides; empty when there is nothing to decide.
    question = models.CharField(max_length=13, choices=Question.choices, blank=True)
    # What was done, for example "Applied"; empty while the question is open.
    result = models.CharField(max_length=60, blank=True)
    # A short reason under the result.
    why = models.CharField(max_length=300, blank=True)
    # Who answered.
    answered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "plan_change"
        # Open questions first, then file order.
        ordering = ["result", "pk"]
