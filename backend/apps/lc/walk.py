"""Module: lc / signed-in walk of the live server.
Signs in on the password page with made-up users, opens the data of every screen, makes every Excel
export and report, and takes a made-up LC pack from its fields to its LC number, with the Word and PDF
files. Everything runs in the sandbox of core/walk.py, so nothing stays and nothing is sent. The
self-check runs it after each deploy; its line on the status page names the step that failed.
Scope: infra; SOW steps 1-6
"""

from http import HTTPStatus

from apps.core.roles import Role
from apps.core.selfcheck import CheckFailed
from apps.core.walk import Browser, body_of, browser_for, made_up_user, sandbox
from apps.lc.walk_pack import PackWalk, made_up_bank, made_up_trade, released_line

# Addresses the screens read.
SCREENS = (
    "/api/me", "/api/trades", "/api/lcs", "/api/plan", "/api/mis", "/api/mails", "/api/masters",
    "/api/reports", "/api/audit", "/api/users", "/api/roles", "/api/rules", "/api/templates",
    "/api/settings/lists", "/api/settings/company", "/api/settings/mailbox",
)  # fmt: skip
# Excel exports of the screens that need no trade chosen, then the twelve reports.
EXPORTS = (
    *(f"/api/exports/{view}" for view in ("trades", "plan", "lcs", "audit", "mis")),
    *(f"/api/reports/R{number}/excel" for number in range(1, 13)),
)  # fmt: skip
# Every role, for the user who opens every screen.
EVERY_ROLE = tuple(Role)


def open_screens(browser: Browser) -> str:
    """Purpose:  Open the data of every screen.
    Inputs:   browser - signed in as an administrator with every role.
    Output:   how many opened.
    Errors:   CheckFailed naming the first address that did not open.
    Security: none.
    Scope:    infra
    """
    # Each address.
    for path in SCREENS:
        # Read.
        status = browser.get(path).status_code
        # Not opened.
        if status != HTTPStatus.OK:
            # Plain reason.
            raise CheckFailed(code="SCREEN_FAILED", message=f"Screens: {path} gave {status}")
    # Done.
    return f"{len(SCREENS)} screens open"


def excel_made(browser: Browser, path: str) -> bool:
    """Purpose:  Make one Excel file and download it.
    Inputs:   browser - signed in; path - the export address.
    Output:   True when an Excel file came back.
    Errors:   none.
    Security: files are read through the API, with its access check.
    Scope:    infra; SOW step 6
    """
    # Made.
    answer = browser.post(path, {"filters": {}})
    # Not made.
    if answer.status_code != HTTPStatus.CREATED:
        # Failed.
        return False
    # Downloaded.
    file = browser.get(answer.json()["url"])
    # An Excel file is a zip file.
    return file.status_code == HTTPStatus.OK and body_of(file).startswith(b"PK")


def make_exports(browser: Browser) -> str:
    """Purpose:  Make every Excel export and report, and download each file.
    Inputs:   browser - signed in as an administrator with every role.
    Output:   how many files were made.
    Errors:   CheckFailed naming the first export that failed.
    Security: none.
    Scope:    infra; SOW step 6
    """
    # Each export.
    for path in EXPORTS:
        # Not made.
        if not excel_made(browser, path):
            # Plain reason.
            raise CheckFailed(code="EXPORT_FAILED", message=f"Excel: {path} did not make a file")
    # Done.
    return f"{len(EXPORTS)} Excel files made"


def walk_pack() -> str:
    """Purpose:  Take a made-up LC pack from its fields to its LC number.
    Inputs:   none.
    Output:   what was done.
    Errors:   CheckFailed naming the step that failed.
    Security: two different Trade users, as the four-eyes rule asks.
    Scope:    infra; SOW step 5
    """
    # Made-up masters and trade.
    bank, trade = made_up_bank(), made_up_trade()
    # Finance releases the line.
    line = released_line(trade, bank, made_up_user(Role.FINANCE)[0])
    # Preparer and approver.
    walk = PackWalk(browser_for(Role.TRADE), browser_for(Role.TRADE), line)
    # Fields and declarations.
    walk.fill()
    # Files, then the rest.
    return f"{walk.files()}, {walk.finish()}"


def walk() -> str:
    """Purpose:  The whole signed-in walk, in the sandbox.
    Inputs:   none.
    Output:   one line saying what was walked.
    Errors:   CheckFailed naming the step that failed; other errors pass up to run_one.
    Security: OWASP A04 - nothing made by the walk stays, and nothing is sent.
    Scope:    infra
    """
    # Nothing stays.
    with sandbox():
        # Administrator with every role.
        admin = browser_for(*EVERY_ROLE, superuser=True)
        # Each part.
        done = [open_screens(admin), make_exports(admin), walk_pack()]
    # One line.
    return "signed in, " + ", ".join(done)
