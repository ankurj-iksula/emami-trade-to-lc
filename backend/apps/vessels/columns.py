"""Module: vessels / record columns filled from the reviewed fields.
The nomination keeps the vessel values other steps read (name, IMO number, ETA, port) as columns.
They are filled when the email arrives and again whenever a user changes the field, so the LC draft,
the checklist and the follow-up emails always use the corrected value.
Scope: SOW step 3; BRD S3-F01..S3-F06, S3-A02; default Q-S3-A02-1
"""

from collections.abc import Callable

from apps.extraction import review
from apps.masters.models import Vessel
from apps.vessels.compliance import digits_of
from apps.vessels.figures import amount_in
from apps.vessels.models import VesselNomination
from apps.vessels.records import as_datetime

# Checklist lines that look at each field; a changed value needs a new reason.
LINES_OF = {
    "imo_number": ("imo",),
    "cargo_capacity_m3": ("capacity",),
    "insurance_status": ("insurance",),
    "hm_insurance": ("insurance",),
    "eta": ("insurance", "age"),
    "discharge_port": ("port",),
    "built_year": ("age",),
    "demurrage": ("demurrage",),
    "classification_society": ("class",),
}


def cubic_metres(text: str) -> int | None:
    """Purpose:  A capacity as a whole number of cubic metres, only when written in cubic metres.
    Inputs:   text - the capacity as read.
    Output:   the number, or None for another unit or no number.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F04; default Q-S3-F04-1 (no unit conversion)
    """
    # The figure in cubic metres, if any.
    number = amount_in(text, "m3")
    # Whole cubic metres.
    return int(number) if number is not None else None


def imo_columns(text: str) -> dict:
    """Purpose:  The IMO number and the vessel master row it names.
    Inputs:   text - the IMO number as read or typed.
    Output:   {"imo_number", "vessel"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F02
    """
    # Digits only, column-sized.
    imo = digits_of(text)[:10]
    # Number and master row, if the master has it.
    return {"imo_number": imo, "vessel": Vessel.objects.filter(imo_number=imo or None).first()}


# Field key to the columns it fills.
COLUMNS: dict[str, Callable[[str], dict]] = {
    "vessel_name": lambda text: {"vessel_name": text[:120]},
    "imo_number": imo_columns,
    "insurance_status": lambda text: {"insurance_status": text[:200]},
    "cargo_capacity_m3": lambda text: {"cargo_capacity_m3": cubic_metres(text)},
    "classification_society": lambda text: {"classification_society": text[:120]},
    "discharge_port": lambda text: {"discharge_port": text[:200]},
    "eta": lambda text: {"eta": as_datetime(text)},
}


def columns_of(values: dict[str, str]) -> dict:
    """Purpose:  Every column a new nomination gets from its reading.
    Inputs:   values - field key to value.
    Output:   column to value.
    Errors:   none.
    Security: none.
    Scope:    BRD S3-F01..S3-F06
    """
    # Collected columns.
    found: dict = {}
    # Each field that fills a column.
    for key, fill in COLUMNS.items():
        # Its columns.
        found |= fill(values.get(key, ""))
    # All of them.
    return found


def follow_field(nomination: VesselNomination, key: str) -> None:
    """Purpose:  Bring the record in line with one field a user just changed.
    Inputs:   nomination - the nomination; key - the changed field.
    Output:   none.
    Errors:   none.
    Security: OWASP A04 - a reason given for an earlier value never covers the new one.
    Scope:    default Q-S3-A02-1. Only this field is copied, so a later ETA email or an accepted port
              change is not undone by an edit of another field.
    """
    # Value in use now.
    value = review.values_of(nomination.extraction).get(key, "")
    # Another port as written needs a new choice from the master.
    if key == "discharge_port" and value != nomination.discharge_port:
        # No port chosen.
        nomination.port = None
    # Columns of this field.
    for column, content in COLUMNS.get(key, lambda _text: {})(value).items():
        # New content.
        setattr(nomination, column, content)
    # Lines that look at this field.
    for rule in LINES_OF.get(key, ()):
        # The earlier reason no longer applies.
        nomination.acks.pop(rule, None)
    # Save the record.
    nomination.save()
