"""Module: vessels / nomination and timeline tables.
A nomination links a vessel to a trade; it may wait unlinked until its contract is known (default
Q6). Its vessel fields are read into an extraction and reviewed there. Follow-up emails are linked
to the nomination by vessel name and kept as timeline events. Compliance results are worked out
when shown, never stored, so a changed admin setting applies at once.
Scope: SOW step 3; BRD S3-F01..S3-F09, S3-A01..S3-A07
"""

from django.conf import settings
from django.db import models

from apps.core.models import TrackedModel
from apps.extraction.models import Extraction
from apps.mailbox.models import InboundEmail
from apps.masters.models import Port, Vessel
from apps.trades.models import Trade


class VesselNomination(TrackedModel):
    """Step 3: the vessel the seller nominated for a trade."""

    # Nomination states.
    class Status(models.TextChoices):
        """Where the nomination is."""

        # Waiting for the Trade team.
        PENDING = "pending", "Pending approval"
        # Approved; Step 4 is open.
        APPROVED = "approved", "Approved"
        # Not accepted; the seller must nominate another vessel.
        REJECTED = "rejected", "Not accepted"
        # A later nomination for the same trade took its place before approval.
        REPLACED = "replaced", "Substituted"

    # Trade the vessel carries; empty while no trade matches (default Q6).
    trade = models.ForeignKey(
        Trade, null=True, blank=True, on_delete=models.CASCADE, related_name="nominations"
    )
    # Vessel master row, matched by IMO number.
    vessel = models.ForeignKey(Vessel, null=True, blank=True, on_delete=models.PROTECT)
    # Vessel name as written; the key that links follow-up emails.
    vessel_name = models.CharField(max_length=120, db_index=True)
    # Contract reference as read, used to link the nomination later.
    reference = models.CharField(max_length=80, blank=True, db_index=True)
    # IMO number from the Q88.
    imo_number = models.CharField(max_length=10, blank=True)
    # Insurance text from the Q88.
    insurance_status = models.CharField(max_length=200, blank=True)
    # Cargo capacity from the Q88, in cubic metres.
    cargo_capacity_m3 = models.PositiveIntegerField(null=True, blank=True)
    # Classification society from the Q88.
    classification_society = models.CharField(max_length=120, blank=True)
    # Discharge port as written.
    discharge_port = models.CharField(max_length=200, blank=True)
    # Matching record of the port master, chosen by a user (Q-S3-F06-1).
    port = models.ForeignKey(Port, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # Latest estimated arrival.
    eta = models.DateTimeField(null=True, blank=True)
    # Latest estimated departure.
    etd = models.DateTimeField(null=True, blank=True)
    # Total discharged so far, in metric tonnes.
    discharged_mt = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    # Fields read from the nomination email and Q88.
    extraction = models.ForeignKey(
        Extraction, null=True, blank=True, on_delete=models.PROTECT, related_name="nominations"
    )
    # First reading, kept when a later Q88 of the same vessel took its place (Q-S3-A04-1).
    earlier_extraction = models.ForeignKey(
        Extraction, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Review state.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    # A user confirmed or chose the link to the trade (Q-S3-F09-1).
    link_confirmed = models.BooleanField(default=False)
    # The contract ships on this vessel beside others, so a new nomination never takes its place.
    kept = models.BooleanField(default=False)
    # A user took the vessel off its trade, so the system does not link it there again by itself.
    taken_off = models.BooleanField(default=False)
    # Conditions the user accepted: rule id to the reason given (Q-S3-A05-1).
    acks = models.JSONField(default=dict, blank=True)
    # Who approved or turned down the vessel.
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # When the vessel was approved or turned down.
    decided_at = models.DateTimeField(null=True, blank=True)
    # Reason given when the vessel was turned down.
    decision_reason = models.CharField(max_length=300, blank=True)
    # When a user closed the voyage (Q-S3-A07-1); empty while it runs.
    voyage_closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "vessels_nomination"
        # Newest first.
        ordering = ["-created_at", "-id"]


class VesselEvent(models.Model):
    """One entry of the vessel timeline: the nomination, an ETA, ETD, NOR or discharge update."""

    # Event types on the timeline.
    class Kind(models.TextChoices):
        """What happened."""

        # Nomination received.
        NOMINATION = "nomination", "Nomination"
        # Arrival estimate changed.
        ETA = "eta", "ETA update"
        # Departure estimate changed.
        ETD = "etd", "ETD update"
        # Loading reported.
        LOADING = "loading", "Loading update"
        # Cargo discharged.
        DISCHARGE = "discharge", "Discharge update"
        # Discharge port changed; waits for a user (Q-S3-A06-2).
        PORT_CHANGE = "portchange", "Port change"
        # Any other update about the vessel.
        OTHER = "other", "Vessel update"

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
    # Reading the event was made from; empty for the nomination entry.
    extraction = models.ForeignKey(
        Extraction, null=True, blank=True, on_delete=models.PROTECT, related_name="vessel_events"
    )
    # Plain sentence shown on the timeline.
    note = models.CharField(max_length=300, blank=True)
    # Original sender of an email a colleague forwarded (Q-S3-M03-1); empty otherwise.
    original_sender = models.CharField(max_length=254, blank=True)
    # When the original was sent; empty when not forwarded or not readable.
    original_at = models.DateTimeField(null=True, blank=True)
    # The original date of a forwarded email was not readable, so the forward date is used.
    date_unsure = models.BooleanField(default=False)
    # When a user accepted a port change; empty otherwise.
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "vessels_event"
        # Arrival order.
        ordering = ["id"]

    @property
    def trade(self) -> Trade | None:
        """Purpose:  The trade of the event, so the mailbox can link the email or file to it.
        Inputs:   none.
        Output:   the trade of its nomination.
        Errors:   none.
        Security: none.
        Scope:    BRD S3-A06
        """
        # Through the nomination.
        return self.nomination.trade
