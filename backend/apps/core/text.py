"""Module: core / text that the database can store.
Scope: SOW steps 1-4, PostgreSQL limits
"""


def storable(text: str, limit: int | None = None) -> str:
    """Purpose:  Text as PostgreSQL can store it: without NUL characters, which some PDF files and emails
              hold, and not too long.
    Inputs:   text; limit - most characters, or None.
    Output:   the text.
    Errors:   none.
    Security: one odd email must not stop the mailbox check (OWASP A10).
    Scope:    SOW step 1, PostgreSQL limits
    """
    # PostgreSQL refuses this character.
    return text.replace("\x00", "")[:limit]
