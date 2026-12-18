"""Module: reports / tables worked out from the consolidated MIS view.
Table builders for R5 LC register, R6 supplier performance, R7 bank-wise LC distribution, R8 cycle
time and R11, the consolidated view, which is also the export of the MIS screen. Each builder takes the
checked filters and the user and gives (title, columns, rows). Costs follow the financing view right
(Q-S6-A06-1).
Scope: BRD S6-A02 to S6-A06, S6-D02, S6-D03, S6-W05; defaults Q-S6-D01-1, Q-S6-F17-1, Q-S6-M02-1
"""

from apps.lc.models import LCApplication
from apps.masters.models import Bank
from apps.reports.mis import all_rows, public_row, sees_costs
from apps.reports.stats import bank_stats, gap, supplier_stats
from apps.reports.tables import own_rows, scoped
from apps.reports.tranches import LC_STATUS

# Seconds in an hour and in a day.
HOUR, DAY = 3600, 86400
# Title of every average confirmation cost (Q-S6-A03-2).
AVERAGE_COST = "Average confirmation cost (simple average)"
# Column titles of R5.
R5_COLUMNS = [
    "Trade ID",
    "TC number",
    "Vessel",
    "Bank",
    "LC number",
    "Quantity (MT)",
    "Amount",
    "Currency",
    "Tenor (days)",
    "Status",
    "Issued on",
]
# Column titles of R6.
R6_COLUMNS = [
    "Supplier",
    "In supplier master",
    "LC count",
    "Total LC value (USD)",
    AVERAGE_COST,
    "Discharged (MT)",
    "On time",
    "Delayed",
]
# Statistic keys of R6, in column order.
R6_KEYS = (
    "supplier",
    "supplierInMaster",
    "lcCount",
    "totalUsd",
    "avgConfPct",
    "dischargedMt",
    "onTime",
    "delayed",
)
# Column titles of R7.
R7_COLUMNS = ["Bank", "LC count", "LC value (USD)", AVERAGE_COST]
# Column titles of R8.
R8_COLUMNS = [
    "Trade ID",
    "TC number",
    "Bank",
    "TC received",
    "TC confirmed",
    "Hours to confirm",
    "Vessel approved",
    "LC pack approved",
    "Days to LC pack",
]
# Column titles and MisRow keys of the MIS export, in order ("dates.x" reads the row's date stamps).
MIS_COLUMNS = (
    ("Trade ID", "tradeId"),
    ("TC number", "tcNo"),
    ("Contract number", "contractNo"),
    ("Supplier", "supplier"),
    ("In supplier master", "supplierInMaster"),
    ("Commodity in the master", "commodityMaster"),
    ("Commodity as written", "commodity"),
    ("Quantity (MT)", "qtyMt"),
    ("Price (USD per MT)", "priceUsd"),
    ("From TC", "fromTc"),
    ("Vessel", "vessel"),
    ("Discharged (MT)", "dischargedMt"),
    ("Bank", "bank"),
    ("Allocated (MT)", "allocatedMt"),
    ("Funding code", "fundingCode"),
    ("Confirmation cost (% per year)", "confPct"),
    ("LC number", "lcNo"),
    ("LC amount (USD)", "lcAmountUsd"),
    ("LC status", "lcStatus"),
    ("Stage", "stage"),
    ("TC received", "dates.tcReceived"),
    ("TC confirmed", "dates.tcConfirmed"),
    ("Contract confirmed", "dates.contractConfirmed"),
    ("Vessel approved", "dates.vesselApproved"),
    ("Allocation approved", "dates.allocationApproved"),
    ("LC draft submitted", "dates.lcSubmitted"),
    ("LC draft approved", "dates.lcPackApproved"),
    ("LC sent to bank", "dates.lcSent"),
    ("LC issued", "dates.lcIssued"),
)


def bank_names() -> dict[str, str]:
    """Purpose:  Bank names by id text, for readable Excel cells.
    Inputs:   none.
    Output:   {bank id text: name}.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-F09
    """
    # Every bank.
    return {str(pk): name for pk, name in Bank.objects.values_list("pk", "name")}


def r5_row(lc: LCApplication) -> list:
    """Purpose:  One R5 row.
    Inputs:   lc - the LC draft with its bank and trade.
    Output:   the cells, in R5_COLUMNS order.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-A01
    """
    # Cells.
    return [
        lc.trade_id,
        lc.trade.tc_reference,
        lc.vessel_name,
        str(lc.bank),
        lc.lc_number,
        lc.quantity_mt,
        lc.amount,
        lc.currency,
        lc.tenor_days,
        lc.get_status_display(),
        lc.issued_on,
    ]


def r5_lcs(filters: dict, _user) -> tuple:
    """Purpose:  R5: every LC by bank, with amount, tenor and status. Drafts on hold or cancelled are out.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows).
    Errors:   none.
    Security: none (no funding code or confirmation cost in this report).
    Scope:    BRD S5-A01, S6-F13 to S6-F15
    """
    # LCs with a screen status, with their banks and trades.
    lcs = LCApplication.objects.filter(status__in=LC_STATUS).select_related("bank", "trade")
    # The bank and status filters hold for the LC itself, not only for its trade.
    lcs = scoped(own_rows(lcs.order_by("-pk"), filters, "bank_id", "status"), "trade_id", filters)
    # Report.
    return "LC register", R5_COLUMNS, [r5_row(lc) for lc in lcs]


def r6_suppliers(filters: dict, user) -> tuple:
    """Purpose:  R6: supplier performance (LC count, value, average cost, discharged, on time, delayed).
    Inputs:   filters - checked filters; user - who asks (None for a schedule).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: Q-S6-A06-1 - the average cost is empty without the financing view right.
    Scope:    BRD S6-A03, S6-D02; defaults Q-S6-A03-1, Q-S6-A03-2, Q15
    """
    # Statistics.
    stats = supplier_stats(all_rows(filters), sees_costs(user))
    # Report, one row per supplier, the flag as Yes or No.
    return "Supplier performance", R6_COLUMNS, [[yes_no(stat[key]) for key in R6_KEYS] for stat in stats]


def r7_banks(filters: dict, user) -> tuple:
    """Purpose:  R7: bank-wise LC distribution; every bank is included.
    Inputs:   filters - checked filters; user - who asks (None for a schedule).
    Output:   (title, columns, rows).
    Errors:   none.
    Security: Q-S6-A06-1 - the average cost is empty without the financing view right.
    Scope:    BRD S6-A04, S6-D03; defaults Q-S6-A03-1, Q-S6-A03-2
    """
    # Bank names.
    names = bank_names()
    # Statistics.
    stats = bank_stats(all_rows(filters), sees_costs(user))
    # Rows, bank id replaced by its name.
    data = [[names.get(s["bank"], s["bank"]), s["lcCount"], s["lcValueUsd"], s["avgConfPct"]] for s in stats]
    # Report.
    return "Bank-wise LC distribution", R7_COLUMNS, data


def yes_no(value):
    """Purpose:  A flag as Yes or No, any other value unchanged.
    Inputs:   value - a cell value.
    Output:   "Yes", "No" or the value.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Flags only.
    return ("Yes" if value else "No") if isinstance(value, bool) else value


def r8_row(row: dict, names: dict[str, str]) -> list:
    """Purpose:  One R8 row: the stamps and the two gaps of one tranche.
    Inputs:   row - consolidated row; names - bank names by id.
    Output:   the cells, in R8_COLUMNS order.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # Date stamps.
    d = row["dates"]
    # Cells.
    return [
        row["tradeId"],
        row["tcNo"],
        names.get(row["bank"]),
        d["tcReceived"],
        d["tcConfirmed"],
        rounded(gap(d["tcReceived"], d["tcConfirmed"], HOUR)),
        d["vesselApproved"],
        d["lcPackApproved"],
        rounded(gap(d["vesselApproved"], d["lcPackApproved"], DAY)),
    ]


def r8_cycle(filters: dict, _user) -> tuple:
    """Purpose:  R8: hours from TC email to TC confirmed, and days from vessel approval to LC pack approved.
    Inputs:   filters - checked filters; _user - unused.
    Output:   (title, columns, rows), one row per bank tranche.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05; default Q-S6-W05-1 (no targets)
    """
    # Bank names.
    names = bank_names()
    # Report.
    return "Cycle time", R8_COLUMNS, [r8_row(row, names) for row in all_rows(filters)]


def rounded(value: float | None) -> float | None:
    """Purpose:  Round a measure to one place.
    Inputs:   value - number or None.
    Output:   the rounded number or None.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-W05
    """
    # Empty stays empty.
    return None if value is None else round(value, 1)


def mis_rows(filters: dict, user) -> tuple:
    """Purpose:  The consolidated MIS view as a table (export "mis").
    Inputs:   filters - checked filters; user - who asks.
    Output:   (title, columns, rows), one row per bank tranche.
    Errors:   none.
    Security: Q-S6-A06-1 - funding code and cost empty without the financing view right.
    Scope:    BRD S6-A02, S6-A06
    """
    # Bank names.
    names = bank_names()
    # Rows in the screen shape.
    rows = [public_row(row, sees_costs(user)) for row in all_rows(filters)]
    # Cells in column order, bank id as its name, flags as Yes or No.
    data = [[cell(row, key, names) for _title, key in MIS_COLUMNS] for row in rows]
    # Report.
    return "MIS", [title for title, _key in MIS_COLUMNS], data


def cell(row: dict, key: str, names: dict[str, str]):
    """Purpose:  One MIS export cell: a bank as its name, a flag as Yes or No, others unchanged.
    Inputs:   row - MisRow; key - column key; names - bank names by id.
    Output:   the cell value.
    Errors:   none.
    Security: none.
    Scope:    BRD S6-A06
    """
    # Raw value; "dates.x" is key x of the row's date stamps.
    value = row["dates"][key[6:]] if key.startswith("dates.") else row[key]
    # Bank name.
    if key == "bank":
        # Name, else the id.
        return names.get(value, value)
    # Flags as words.
    return yes_no(value)
