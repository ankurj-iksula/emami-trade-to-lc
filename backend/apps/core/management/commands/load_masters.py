"""Module: core / load_masters command.
`python manage.py load_masters masters.xlsx --files forms --check` checks the master workbook the client
filled; without --check it loads it. All or nothing: with any problem nothing is saved. Safe to run again.
Scope: D27 (all data comes from masters)
"""

from pathlib import Path
from zipfile import BadZipFile

from django.core.management.base import BaseCommand, CommandError
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.masters.workbook_load import load_workbook_sheets

# Errors of a file that cannot be opened as a workbook.
UNREADABLE = (OSError, ValueError, KeyError, BadZipFile, InvalidFileException)


class Command(BaseCommand):
    """Load the master workbook."""

    # Shown by manage.py help.
    help = "Check or load the filled master workbook (suppliers, banks, documents, users, settings)."

    def add_arguments(self, parser) -> None:
        """Purpose:  Declare the command's arguments.
        Inputs:   parser - the argument parser.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    D27
        """
        # The workbook.
        parser.add_argument("workbook", help="the filled Excel file")
        # Word forms of the banks.
        parser.add_argument("--files", help="folder with the bank Word forms named in sheet M3")
        # Sheets to leave out, for example the users until their roles are confirmed.
        parser.add_argument("--skip", nargs="+", default=[], help="sheets to leave out, for example M7")
        # Check only.
        parser.add_argument("--check", action="store_true", help="only list the problems, save nothing")

    def handle(self, *args, **options) -> None:
        """Purpose:  Check or load the workbook and print the result.
        Inputs:   args - unused; options - workbook, files, skip, check.
        Output:   none; prints the rows per sheet.
        Errors:   CommandError for an unreadable file, or with the list of problems.
        Security: run by the server administrator only; no password is read or set.
        Scope:    D27
        """
        # Folder of the Word forms.
        files = Path(options["files"]) if options["files"] else None
        # The sheets to use.
        book = without(book_at(options["workbook"]), options["skip"])
        # Load, or only check.
        counts, problems = load_workbook_sheets(book, files, not options["check"])
        # Problems: nothing was saved.
        if problems:
            # Every problem on its own line.
            raise CommandError("Nothing was saved. Please correct:\n" + "\n".join(problems))
        # Rows per sheet.
        for title, count in counts.items():
            # One line.
            self.stdout.write(f"{title}: {count}")
        # What happened.
        self.stdout.write("Checked, nothing saved." if options["check"] else "Loaded.")


def without(book, skipped: list[str]):
    """Purpose:  Leave sheets out of a load; the Excel file itself is not changed.
    Inputs:   book - the open workbook; skipped - starts of sheet titles, for example ["M7"].
    Output:   the workbook without those sheets.
    Errors:   CommandError when no sheet has that start, so a typing mistake never loads a sheet.
    Security: OWASP A01 - the users sheet can be left out until its roles are confirmed.
    Scope:    D27
    """
    # Each sheet to leave out.
    for start in skipped:
        # Sheets with this start.
        found = [sheet for sheet in book if sheet.title.startswith(start)]
        # A typing mistake.
        if not found:
            # Stop before anything is loaded.
            raise CommandError(f'No sheet starts with "{start}".')
        # Out of the copy in memory.
        book.remove(found[0])
    # What is left.
    return book


def book_at(path: str):
    """Purpose:  Open the workbook.
    Inputs:   path - the Excel file.
    Output:   the openpyxl workbook, with the results of its formulas.
    Errors:   CommandError when it cannot be read.
    Security: formulas and macros are never run.
    Scope:    D27
    """
    try:
        # Values only.
        return load_workbook(path, data_only=True)
    except UNREADABLE as error:  # failure path
        # Plain message.
        raise CommandError(f"The Excel file cannot be read: {path}") from error
