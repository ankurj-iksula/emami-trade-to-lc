"""Module: tests / corrected vessel values.
A value the user corrects on Step 3 must reach the vessel record, because the LC draft, the checklist
and the follow-up emails read it from there.
Scope: SOW step 3; BRD S3-A02; default Q-S3-A02-1
"""

import pytest

from apps.vessels.models import VesselEvent, VesselNomination
from tests.test_step_3 import act, confident, detail, nominate, trade  # noqa: F401 - shared fixtures


@pytest.fixture
def client(api):
    # The signed-in Trade team client.
    return api[0]


def edit(client, trade, key: str, value: str):  # noqa: F811 - the fixture's trade
    # Correct one vessel field.
    body = {"type": "editField", "doc": "q88", "key": key, "value": value}
    # It must be accepted.
    assert act(client, trade, body).status_code == 200


def test_corrections_reach_the_vessel_record(trade, client, mail_world, confident):  # noqa: F811
    """Name, IMO number, port and ETA on the record follow the user's corrections."""
    # Email arrives.
    nominate(mail_world)
    # Each correction.
    for key, value in (
        ("vessel_name", "Right Star"),
        ("imo_number", "9074729"),
        ("discharge_port", "Haldia"),
        ("eta", "2025-10-02"),
    ):
        # Through the screen's command.
        edit(client, trade, key, value)
    # The record the LC draft reads.
    record = VesselNomination.objects.get()
    # Every value is the corrected one.
    assert (record.vessel_name, record.imo_number, record.discharge_port, record.eta.date().isoformat()) == (
        "Right Star",
        "9074729",
        "Haldia",
        "2025-10-02",
    )
    # The trade card shows it too.
    assert detail(client, trade)["vessel"] == "Right Star"


def test_revert_puts_the_read_value_back(trade, client, mail_world, confident):  # noqa: F811
    """Reverting a correction puts the value as read back on the record."""
    # Email arrives.
    nominate(mail_world)
    # Wrong correction.
    edit(client, trade, "vessel_name", "Wrong Star")
    # Undone.
    act(client, trade, {"type": "revertField", "doc": "q88", "key": "vessel_name"})
    # As read.
    assert VesselNomination.objects.get().vessel_name == "MT Test Star"


def test_edit_keeps_a_later_eta(trade, client, mail_world, confident):  # noqa: F811
    """Correcting another field does not undo the ETA of a later follow-up email."""
    # Nomination, then an ETA update.
    nominate(mail_world)
    # The update moves the ETA.
    nominate(mail_world, "vessel_update_eta.txt", "ETA update MT Test Star")
    # It is on the timeline.
    assert VesselEvent.objects.filter(kind="eta").count() == 1
    # Another field is corrected.
    edit(client, trade, "discharge_port", "Haldia")
    # ETA of the update stays.
    assert VesselNomination.objects.get().eta.date().isoformat() == "2025-09-25"


def test_changed_value_needs_a_new_reason(trade, client, mail_world, confident):  # noqa: F811
    """A reason given for a line is dropped when the value behind that line changes."""
    # Email arrives.
    nominate(mail_world)
    # Reason for the insurance line.
    act(client, trade, {"type": "ackCondition", "rule": "insurance", "reason": "Cover seen"})
    # The hull cover is changed to an expired one.
    edit(client, trade, "hm_insurance", "Test Hull Insurers, 2020-01-01")
    # The reason is gone.
    assert detail(client, trade)["accepted"] == {}
