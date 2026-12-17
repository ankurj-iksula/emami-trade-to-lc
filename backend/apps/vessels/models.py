"""Module: vessels / nomination, compliance and timeline tables.
A nomination links a vessel to a trade. Compliance checks come from the Q88 fields and the vessel
master. Follow-up emails are linked to the nomination by vessel name and kept as timeline events.
Scope: SOW step 3
"""

from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.mailbox.models import InboundEmail
from apps.masters.models import Vessel
from apps.trades.models import Trade


class VesselNomination(TrackedModel):
    """Step 3: the vessel the seller nominated for a trade."""

    # Nomination states.
    class Status(models.TextChoices):
        """Where the nomination is."""

        # Waiting for the Trade team.
        PENDING = "pending", "Pending approval"
        # Approved; financing request is created.
        APPROVED = "approved", "Approved"
        # Rejected; the seller must nominate again.
        REJECTED = "rejected", "Rejected"
        # Discharge finished.
        COMPLETED = "completed", "Completed"

    # Trade the vessel carries.
    trade = models.ForeignKey(Trade, on_delete=models.CASCADE, related_name="nominations")
    # Vessel master row, once matched by IMO number.
    vessel = models.ForeignKey(Vessel, null=True, blank=True, on_delete=models.PROTECT)
    # Vessel name as written; the key that links follow-up emails.
    vessel_name = models.CharField(max_length=120, db_index=True)
    # IMO number from the Q88.
    imo_number = models.CharField(max_length=10, blank=True)
    # Insurance status from the Q88.
    insurance_status = models.CharField(max_length=200, blank=True)
    # Cargo capacity from the Q88, in cubic metres.
    cargo_capacity_m3 = models.PositiveIntegerField(null=True, blank=True)
    # Classification society from the Q88.
    classification_society = models.CharField(max_length=120, blank=True)
    # Discharge port.
    discharge_port = models.CharField(max_length=200, blank=True)
    # Latest estimated arrival.
    eta = models.DateTimeField(null=True, blank=True)
    # Latest estimated departure.
    etd = models.DateTimeField(null=True, blank=True)
    # Total discharged so far, in metric tonnes.
    discharged_mt = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    # Fields read from the nomination email and Q88.
    extraction = models.ForeignKey(Extraction, null=True, blank=True, on_delete=models.PROTECT)
    # Review state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "vessels_nomination"
        # Newest first.
        ordering = ["-created_at"]


class ComplianceCheck(models.Model):
    """One line of the compliance checklist for a nomination."""

    # Check results.
    class Result(models.TextChoices):
        """Outcome of one rule."""

        # Rule met.
        PASS = "pass", "Pass"
        # Rule not met.
        FAIL = "fail", "Mismatch"
        # A certificate or inspection is out of date.
        EXPIRED = "expired", "Expired"
        # Data missing; a person must check.
        UNKNOWN = "unknown", "Needs check"

    # Nomination checked.
    nomination = models.ForeignKey(VesselNomination, on_delete=models.CASCADE, related_name="checks")
    # Rule key, for example capacity_vs_quantity.
    rule = models.CharField(max_length=64)
    # Label shown on screen.
    label = models.CharField(max_length=120)
    # Outcome.
    result = models.CharField(max_length=8, choices=Result.choices)
    # Short reason shown next to the result.
    detail = models.CharField(max_length=300, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "vessels_compliance_check"
        # One line per rule per nomination.
        constraints = [
            models.UniqueConstraint(fields=["nomination", "rule"], name="vessels_check_rule_unique"),
        ]


class VesselEvent(models.Model):
    """One entry of the vessel timeline: nomination, ETA/ETD update, discharge or completion."""

    # Event types on the timeline.
    class Kind(models.TextChoices):
        """What happened."""

        # Nomination received.
        NOMINATED = "nominated", "Nominated"
        # Arrival estimate changed.
        ETA = "eta", "ETA update"
        # Departure estimate changed.
        ETD = "etd", "ETD update"
        # Cargo discharged.
        DISCHARGE = "discharge", "Discharge"
        # Discharge finished.
        COMPLETED = "completed", "Completed"

    # Nomination the event belongs to.
    nomination = models.ForeignKey(VesselNomination, on_delete=models.CASCADE, related_name="events")
    # What happened.
    kind = models.CharField(max_length=10, choices=Kind.choices)
    # When it happened or is expected.
    event_at = models.DateTimeField()
    # Quantity discharged in this event, in metric tonnes.
    quantity_mt = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    # Port named in the email.
    port = models.CharField(max_length=200, blank=True)
    # Email the event came from.
    source_email = models.ForeignKey(InboundEmail, null=True, blank=True, on_delete=models.SET_NULL)
    # Short note.
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "vessels_event"
        # Timeline order.
        ordering = ["nomination", "event_at"]
