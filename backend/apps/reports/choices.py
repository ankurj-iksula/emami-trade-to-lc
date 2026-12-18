"""Module: reports / choices of the MIS supplier and vessel filters.
The two filters offer every master record and every name that only a trade has, so a seller or a
vessel that is not in the masters can be filtered too. Each choice says whether it is in the master.
Scope: BRD S6-A01; defaults Q-S6-A01-1, Q-S6-M02-1
"""

from apps.masters.models import Supplier, Vessel
from apps.vessels.records import plain_name


def choice_list(items) -> list[dict]:
    """Purpose:  Filter choices in the screen shape, in alphabetical order.
    Inputs:   items - (value, label, in the master) triples.
    Output:   list of {"value", "label", "inMaster"}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01
    """
    # By label, whatever the case.
    ordered = sorted(items, key=lambda item: item[1].lower())
    # Screen shape.
    return [{"value": value, "label": label, "inMaster": known} for value, label, known in ordered]


def supplier_choices(rows: list[dict]) -> list[dict]:
    """Purpose:  Choices of the supplier filter.
    Inputs:   rows - every consolidated row, before the filters.
    Output:   the choices; the value is the master id, or the name of a seller not in the master.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01; default Q-S6-M02-1
    """
    # Sellers with no master record; a trade with no seller gives no choice.
    written = {row["supplier"] for row in rows if not row["supplierInMaster"]} - {""}
    # Master records, then those names.
    known = [(str(pk), name, True) for pk, name in Supplier.objects.values_list("pk", "name")]
    # In order.
    return choice_list([*known, *((name, name, False) for name in written)])


def vessel_choices(rows: list[dict]) -> list[dict]:
    """Purpose:  Choices of the vessel filter; "MT X", "mv x" and "X" are one choice.
    Inputs:   rows - every consolidated row, before the filters.
    Output:   the choices; the value is the vessel's name, as in the master when it is there.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A01
    """
    # Names on the trades, by plain name.
    found = {plain_name(name): (name, False) for row in rows for name in filter(None, row["_vessels"])}
    # The master's spelling wins.
    found |= {plain_name(name): (name, True) for name in Vessel.objects.values_list("name", flat=True)}
    # In order.
    return choice_list((name, name, known) for name, known in found.values())
