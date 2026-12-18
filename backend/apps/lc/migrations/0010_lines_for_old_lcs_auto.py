"""Module: lc / give every LC made before the LC plan its own line.
Until now an LC belonged to a bank's share of a trade. Now it belongs to a line of the LC plan. Without a
line an old LC would disappear from the screens, the bank limits and MIS.
Scope: decisions D31, D32
"""

from decimal import Decimal

from django.db import migrations
from django.utils import timezone

# States in which the bank has the application.
AT_BANK = ("sent", "issued")
# Old states that no longer exist, with the state that takes their place.
NEW_STATE = {"sent": "given", "onHold": "draft"}
# Smallest part of a rate.
RATE_STEP = Decimal("0.0001")


def payment_of(days: int | None) -> dict:
    """Purpose:  The payment type of an old LC.
    Inputs:   days - its tenor; 0 is at sight, None is not known.
    Output:   columns of the line.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Not known; a user fills it in.
    if days is None:
        # Empty.
        return {}
    # At sight, or a number of days.
    return {"payment_kind": "usance", "payment_days": days} if days else {"payment_kind": "sight"}


def rate_of(pack) -> Decimal | None:
    """Purpose:  The price per MT of an old LC.
    Inputs:   pack - the LC.
    Output:   amount divided by quantity, or None when one is missing.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # Both are needed.
    return (pack.amount / pack.quantity_mt).quantize(RATE_STEP) if pack.amount and pack.quantity_mt else None


def given_on(pack):
    """Purpose:  The day the bank got an old application.
    Inputs:   pack - the LC.
    Output:   the date in India time, or None when the bank does not have it.
    Errors:   none.
    Security: none.
    Scope:    decision D32
    """
    # Sent or issued; an LC put on hold after it was sent is at the bank too.
    at_bank = pack.sent_at or (pack.updated_at if pack.status in AT_BANK else None)
    # Date only.
    return timezone.localdate(at_bank) if at_bank else None


def make_lines(apps, schema_editor) -> None:
    """Purpose:  Make the lines and rename the old states.
    Inputs:   apps - historical app registry; schema_editor - unused.
    Output:   none.
    Errors:   none.
    Security: OWASP A08 - an LC the bank has stays locked, because its line has the date.
    Scope:    decisions D31, D32
    """
    # Models as they are at this migration.
    lines, packs = apps.get_model("plan", "LCLine"), apps.get_model("lc", "LCApplication")
    # Every LC without a line; a cancelled one stays a record of the past.
    for pack in packs.objects.filter(line__isnull=True).exclude(status="cancelled"):
        # Date at the bank.
        day = given_on(pack)
        # Its line.
        line = lines.objects.create(
            trade_id=pack.trade_id,
            bank_id=pack.bank_id,
            vessel_text=pack.vessel_name[:120],
            quantity_mt=pack.quantity_mt,
            rate=rate_of(pack),
            currency=pack.currency,
            given_on=day,
            given_by_id=pack.sent_by_id if day else None,
            **payment_of(pack.tenor_days),
        )
        # At the bank, unless it is issued; else the state that takes the place of the old one.
        state = "given" if day and pack.status != "issued" else NEW_STATE.get(pack.status, pack.status)
        # These columns only, so the last change of the LC stays as it was.
        packs.objects.filter(pk=pack.pk).update(line_id=line.pk, status=state)


class Migration(migrations.Migration):
    """Register the step."""

    # After the line column.
    dependencies = [("lc", "0009_lc_lines_auto")]
    # Backward leaves the lines.
    operations = [migrations.RunPython(make_lines, migrations.RunPython.noop)]
