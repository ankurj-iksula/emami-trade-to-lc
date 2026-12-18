"""Module: lc / values a bank's FEMA form asks for.
The FEMA declaration is the bank's fixed text filled with the trade data. Any other choice or value the
form asks for is a placeholder {{ fema_<name> }} in the bank's Word template: the user enters its value
on the draft, and the pack waits until every one is filled. The system never fills them.
Scope: SOW step 5; BRD S5-W13, S5-D02, S5-F17; default Q-S5-F17-1
"""

import re

from apps.core.errors import ValidationFailed

# Start of the placeholder of a FEMA value in the bank's Word template.
PREFIX = "fema_"
# Name of one value, as it stands after the prefix.
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")
# Most values on one draft, and longest value.
MAX_VALUES, MAX_CHARS = 30, 500


def bad(message: str) -> ValidationFailed:
    """Purpose:  The error for FEMA values that cannot be used.
    Inputs:   message - plain sentence.
    Output:   the error to raise.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F17
    """
    # Same code as the other declarations.
    return ValidationFailed(code="DECLARATION_INVALID", message=message)


def checked(name, text) -> str:
    """Purpose:  Check one FEMA value.
    Inputs:   name - its name; text - the typed value.
    Output:   the trimmed text.
    Errors:   ValidationFailed for a name or a value of the wrong form.
    Security: OWASP A03 - names are limited to placeholder names, values to plain text.
    Scope:    BRD S5-F17
    """
    # Placeholder names only.
    if not NAME.fullmatch(str(name)):
        # Plain message.
        raise bad("Name each FEMA value with letters, digits and underscores, for example purpose_code.")
    # Text of a fitting length.
    if not isinstance(text, str) or len(text) > MAX_CHARS:
        # Plain message.
        raise bad(f"Enter each FEMA value as a text of at most {MAX_CHARS} characters.")
    # Trimmed.
    return text.strip()


def merged(stored: dict, typed) -> dict[str, str]:
    """Purpose:  The FEMA values of a draft after the user typed some of them.
    Inputs:   stored - the values now; typed - {name: text}; a null text removes the value.
    Output:   every value by name.
    Errors:   ValidationFailed for anything else, or too many values.
    Security: OWASP A03 - size and form checked.
    Scope:    BRD S5-F17; default Q-S5-F17-1
    """
    # An object only.
    if not isinstance(typed, dict):
        # Plain message.
        raise bad("Send the FEMA values as names with their texts.")
    # Typed values over the stored ones, without the removed ones.
    kept = {name: text for name, text in (stored | typed).items() if text is not None}
    # A form asks for a handful.
    if len(kept) > MAX_VALUES:
        # Plain message.
        raise bad(f"Enter at most {MAX_VALUES} FEMA values.")
    # Each checked.
    return dict(zip(kept, map(checked, kept, kept.values()), strict=True))


def asked(stored: dict, placeholders: set[str]) -> dict[str, str]:
    """Purpose:  Add the values the bank's templates ask for that the draft does not hold yet.
    Inputs:   stored - the values now; placeholders - every placeholder name of the bank's templates.
    Output:   the values by name; an asked value with no text yet is empty, and an empty one no template
              asks for any more is gone.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F17; default Q-S5-F17-1
    """
    # Names the templates ask for.
    names = [name.removeprefix(PREFIX) for name in sorted(placeholders) if name.startswith(PREFIX)]
    # Filled values stay.
    filled = {name: text for name, text in stored.items() if text}
    # Asked ones first, then the filled ones.
    return dict.fromkeys(names, "") | filled


def for_template(stored: dict) -> dict[str, str]:
    """Purpose:  The FEMA values as Word template placeholders.
    Inputs:   stored - the values by name.
    Output:   "fema_<name>" to text.
    Errors:   none.
    Security: none; the documents engine escapes every value.
    Scope:    BRD S5-D02
    """
    # Prefixed names.
    return {PREFIX + name: text for name, text in stored.items()}


def gaps(app) -> list[str]:
    """Purpose:  Say which FEMA values are still empty.
    Inputs:   app - the LC application.
    Output:   one sentence, or an empty list.
    Errors:   none.
    Security: OWASP A04 - a form with open questions is not submitted.
    Scope:    BRD S5-F17; default Q-S5-F17-1
    """
    # Names in plain words.
    names = [name.replace("_", " ") for name, text in app.fema_values.items() if not text]
    # One sentence for all.
    return [f"Enter the values the FEMA form asks for: {', '.join(names)}."] if names else []


def shown(stored: dict) -> str:
    """Purpose:  The FEMA values as one text for the audit log.
    Inputs:   stored - the values by name.
    Output:   for example "purpose code: P1"; "" when none is filled.
    Errors:   none.
    Security: none.
    Scope:    BRD S5-F17
    """
    # Filled ones only.
    return "; ".join(f"{name.replace('_', ' ')}: {text}" for name, text in stored.items() if text)
