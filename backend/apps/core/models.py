"""Module: core / audit trail table.
One row for every action a user or the system takes on a business record.
Rows are only ever added; nothing in the application updates or deletes them.
Scope: SOW step 4 (audit trail of allocation, quotes and approval) and every step's user actions
"""

from django.conf import settings
from django.db import models


class AuditEntry(models.Model):
    """Purpose:  Store one action taken on one business record.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: OWASP A09 - who did what and when; changed values only in their own columns, no secrets.
    Scope:    SOW steps 1-6
    """

    # When the action happened.
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    # Who acted; empty when the system acted (for example the mail reader).
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    # What happened, for example CONTRACT_APPROVED.
    action = models.CharField(max_length=64, db_index=True)
    # Which kind of record, for example trades.TradeConfirmation.
    record_type = models.CharField(max_length=64)
    # Which record, by id.
    record_id = models.CharField(max_length=64, db_index=True)
    # Short note, for example the changed field names.
    note = models.CharField(max_length=500, blank=True)
    # Field a user changed, with its value before and after; empty for other actions.
    field = models.CharField(max_length=120, blank=True)
    # Value before.
    old_value = models.CharField(max_length=500, blank=True)
    # Value after.
    new_value = models.CharField(max_length=500, blank=True)
    # Trade the record belongs to, so one trade's history is one query; empty for master data.
    trade_ref = models.CharField(max_length=32, blank=True, db_index=True)

    class Meta:
        """Purpose:  Table options for the audit trail.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "core_audit_entry"
        # Newest first in lists.
        ordering = ["-created_at"]
        # Lookups by record are the common query.
        indexes = [models.Index(fields=["record_type", "record_id"])]


class TrackedModel(models.Model):
    """Base for every business table: creation and last-change times."""

    # When the row was created.
    created_at = models.DateTimeField(auto_now_add=True)
    # When the row last changed.
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Abstract: no table of its own."""

        # Only child tables are created.
        abstract = True


class FailedSignIn(models.Model):
    """One failed password sign-in, kept for the sign-in limit (apps/core/signin_limit.py)."""

    # User name as typed, lower case.
    username = models.CharField(max_length=150, db_index=True)
    # When it failed.
    at = models.DateTimeField(auto_now_add=True, db_index=True)
