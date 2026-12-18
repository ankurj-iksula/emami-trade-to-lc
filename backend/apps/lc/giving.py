"""Module: lc / giving the LC application to the bank.
A person prints the checked documents, gets them signed and gives them to the bank. The recorded date locks
the LC line.
Scope: decisions D32, D36; BRD S5-X04, S5-W17
"""

from datetime import date

from django.utils import timezone

from apps.core.audit import record_action
from apps.core.engines.commands import refuse
from apps.core.errors import ValidationFailed
from apps.lc import checks
from apps.lc.blocks import must_be_free
from apps.lc.models import LCApplication
from apps.lc.packs import Status, base_of, needs_check, open_pack, require_state
from apps.plan.answers import close_for_bank
from apps.plan.models import LCLine


def check_day(day: date, line: LCLine) -> None:
    """Purpose:  Check that an application may go to the bank on a day.
    Inputs:   day; line - with its quote.
    Output:   none.
    Errors:   ValidationFailed when the day is in the future, before the LC date or after the quote ended.
    Security: none.
    Scope:    decisions D32, D36, D43 (a quote without a last day has no end)
    """
    # Last day of the quote, if it has one.
    last = line.quote.valid_until
    # Rules in order.
    rules = (
        (day > timezone.localdate(), "The day cannot be in the future."),
        (
            day < line.lc_date,
            f"The LC date of {line} is {line.lc_date.isoformat()}. It cannot go out earlier.",
        ),
        (last and day > last, f"The funding quote ended on {last}."),
    )
    # First one that is broken.
    broken = next((message for applies, message in rules if applies), None)
    # Not allowed.
    if broken:
        # Its message.
        raise ValidationFailed(code="GIVEN_DATE", message=broken)


def day_of(value, line: LCLine) -> date:
    """Purpose:  Read and check the day an application was given to the bank.
    Inputs:   value - as sent; line.
    Output:   the day.
    Errors:   ValidationFailed; see check_day.
    Security: none.
    Scope:    decisions D32, D36
    """
    # As a date.
    try:
        # The day.
        day = date.fromisoformat(str(value)[:10])
    except ValueError:  # failure path
        # Plain message.
        raise ValidationFailed(code="GIVEN_DATE", message="Enter the day as a date.") from None
    # Allowed.
    check_day(day, line)
    # The day.
    return day


def must_be_ready(app: LCApplication) -> None:
    """Purpose:  Stop an application that is not complete or not checked.
    Inputs:   app - the pack.
    Output:   none.
    Errors:   InvalidTransition with the reason.
    Security: OWASP A01 - with the check switched on, only a pack that a second person approved goes out.
    Scope:    decision D36; BRD S5-A09
    """
    # Nothing keeps it back.
    must_be_free(app)
    # A second person checks in the system.
    if needs_check():
        # Approved only.
        require_state(app, {Status.APPROVED}, "A second person must approve the LC documents first.")
        # Done.
        return
    # Checked on paper: not at the bank yet.
    require_state(app, {Status.DRAFT, Status.SUBMITTED, Status.APPROVED}, "The bank already has this LC.")
    # Complete.
    problems = checks.open_items(app, base_of(app))
    # Say what is missing.
    if problems:
        # All of it.
        refuse(" ".join(problems), code="PACK_NOT_READY")


def give_to_bank(trade, body: dict, user) -> str:
    """Purpose:  Command giveToBank: record that the signed application was given to the bank.
    Inputs:   trade - the trade; body - line and date; user - who.
    Output:   audit sentence.
    Errors:   NotFound; ValidationFailed; InvalidTransition.
    Security: role-checked; locks the line for good; audited.
    Scope:    decisions D32, D36
    """
    # The pack and its line.
    app = open_pack(trade, body)
    # Complete and checked.
    must_be_ready(app)
    # Day and person; the go-ahead makes sure that LC date and validity are known.
    app.line.given_on, app.line.given_by = day_of(body["date"], app.line), user
    # The line is locked from now on.
    app.line.save(update_fields=["given_on", "given_by", "updated_at"])
    # Questions of the plan about it.
    close_for_bank(app.line)
    # State of the pack.
    app.status = Status.GIVEN
    # Saved.
    app.save(update_fields=["status", "updated_at"])
    # History of the line.
    record_action(
        user, "LC_GIVEN", app.line, f"{app.line}: application given to {app.bank} on {app.line.given_on}"
    )
    # For the trade's history.
    return f"Gave the LC application of {app.name} to the bank on {app.line.given_on}"
