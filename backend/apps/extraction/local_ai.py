"""Module: extraction / local AI stand-in.
Rule-based classifier and label-matching extractor with the same methods as AzureOpenAIClient.
Used on a developer machine and in tests when no Azure OpenAI key is set. Never used in Azure.
Scope: infra (local development and tests)
"""

import re

from apps.extraction.readings import Classification, FieldReading
from apps.extraction.schemas import FieldSpec
from apps.mailbox.models import DocumentKind

# Words that point to each kind, checked in this order; first hit wins.
KIND_WORDS = (
    (DocumentKind.BANK_QUOTE, ("funding code", "confirmation cost", "indicative quote")),
    (
        DocumentKind.VESSEL_UPDATE,
        (
            "discharge commenced",
            "discharge completed",
            "discharged quantity",
            "eta update",
            "etd update",
            "port change",
            "change of discharge port",
            "loading commenced",
            "loading completed",
            "notice of readiness",
        ),
    ),
    (DocumentKind.VESSEL_NOMINATION, ("vessel nomination", "q88", "imo number")),
    (DocumentKind.TRADE_CONFIRMATION, ("confirmation of trade", "trade confirmation")),
    (DocumentKind.SALES_CONTRACT, ("sales contract", "contract no", "arbitration")),
)
# Confidence given to a label match; low on purpose so every line gets a human look.
MATCH_CONFIDENCE = 0.6


class LocalAIClient:
    """Keyword classifier and label-matching extractor."""

    def classify(self, subject: str, text: str) -> Classification:
        """Purpose:  Guess the document kind from key words.
        Inputs:   subject - email subject; text - body or document text.
        Output:   kind and confidence (0.5 on a hit, 0.2 for OTHER).
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Search subject and text together, ignoring case.
        haystack = f"{subject}\n{text}".lower()
        # First kind with a matching word.
        for kind, words in KIND_WORDS:
            # Any word is enough.
            if any(word in haystack for word in words):
                # Medium confidence.
                return Classification(kind, 0.5)
        # Nothing matched.
        return Classification(DocumentKind.OTHER, 0.2)

    def extract(self, specs: tuple[FieldSpec, ...], text: str, hints: str) -> list[FieldReading]:
        """Purpose:  Read each field from a "Label: value" or "Label value" line.
        Inputs:   specs - fields to read; text - document text; hints - unused here.
        Output:   one reading per field, empty with confidence 0 when not found.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Lines with outer spaces removed.
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        # One reading per field; the other fields' names tell which lines belong elsewhere.
        return [read_field(spec, lines, names_except(specs, spec)) for spec in specs]


def names_except(specs: tuple[FieldSpec, ...], spec: FieldSpec) -> tuple[str, ...]:
    """Purpose:  The labels and other names of every field except one.
    Inputs:   specs - all fields of the document; spec - the field being read.
    Output:   the names, in lower case.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Names of the other fields only.
    return tuple(
        name.lower() for other in specs if other is not spec for name in (other.label, *other.synonyms)
    )


def read_field(spec: FieldSpec, lines: list[str], others: tuple[str, ...] = ()) -> FieldReading:
    """Purpose:  Find one field's value in the document lines.
    Inputs:   spec - field to read; lines - document lines; others - the other fields' names.
    Output:   the reading.
    Errors:   none.
    Security: labels are escaped before use in a pattern.
    Scope:    infra
    """
    # Label first, then the other names; longest first so "Seller Address" wins over "Seller".
    names = sorted((spec.label, *spec.synonyms), key=len, reverse=True)
    # Try each name on each line.
    for name in names:
        # First line labelled with this name.
        value = value_after(name, lines, others)
        # Stop at the first name that finds a value.
        if value:
            # Found.
            return FieldReading(spec.key, value, MATCH_CONFIDENCE)
    # Not found.
    return FieldReading(spec.key, "", 0.0)


def value_after(name: str, lines: list[str], others: tuple[str, ...]) -> str:
    """Purpose:  The value of the first line labelled with one name.
    Inputs:   name - a field name; lines - document lines; others - the other fields' names.
    Output:   the value, or "" when no line is labelled with the name.
    Errors:   none.
    Security: the name is escaped before use in a pattern.
    Scope:    infra
    """
    # Name at line start, then an optional ":" or "-", then spaces, then the value.
    pattern = re.compile(rf"^{re.escape(name)}(\s*[:\-])?\s+(.+)$", re.IGNORECASE)
    # Matching lines that are not labelled for another field.
    found = (
        match for line in lines if (match := pattern.match(line)) and not belongs_elsewhere(match, others)
    )
    # First value.
    return next((match.group(2).strip() for match in found), "")


def belongs_elsewhere(match: re.Match, others: tuple[str, ...]) -> bool:
    """Purpose:  Tell whether a matched line is really labelled for another field.
    Inputs:   match - the line matched by a field name; others - the other fields' names.
    Output:   True when the line starts with a longer name of another field ("Seller Address"
              for "Seller"), or when the name is followed by another field's name with no ":" in
              between ("Commodity origin: ..." is the origin, not the commodity).
    Errors:   none.
    Security: names are escaped before use in a pattern.
    Scope:    infra (commodity is never read from an origin line)
    """
    # Whole line and the text after the name, in lower case.
    line, rest = match.string.lower(), match.group(2).lower()
    # A longer label of another field at the line start.
    longer = any(len(other) > match.start(2) and line.startswith(other) for other in others)
    # Either a longer label, or another field's name right after this name with no separator.
    return longer or (match.group(1) is None and starts_with_name(rest, others))


def starts_with_name(text: str, names: tuple[str, ...]) -> bool:
    """Purpose:  Tell whether a text starts with one of the names as a whole word.
    Inputs:   text - lower-case text; names - lower-case names.
    Output:   True when it does.
    Errors:   none.
    Security: names are escaped before use in a pattern.
    Scope:    infra
    """
    # Whole word only, so "originally" is not "origin".
    return any(re.match(rf"{re.escape(name)}\b", text) for name in names)
