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
        # One reading per field.
        return [read_field(spec, lines) for spec in specs]


def read_field(spec: FieldSpec, lines: list[str]) -> FieldReading:
    """Purpose:  Find one field's value in the document lines.
    Inputs:   spec - field to read; lines - document lines.
    Output:   the reading.
    Errors:   none.
    Security: labels are escaped before use in a pattern.
    Scope:    infra
    """
    # Label first, then the other names; longest first so "Seller Address" wins over "Seller".
    names = sorted((spec.label, *spec.synonyms), key=len, reverse=True)
    # Try each name on each line.
    for name in names:
        # Name at line start, then ":" or spaces, then the value.
        pattern = re.compile(rf"^{re.escape(name)}\s*[:\-]?\s+(.+)$", re.IGNORECASE)
        # First line that matches.
        value = next((match.group(1).strip() for line in lines if (match := pattern.match(line))), "")
        # Stop at the first name that finds a value.
        if value:
            # Found.
            return FieldReading(spec.key, value, MATCH_CONFIDENCE)
    # Not found.
    return FieldReading(spec.key, "", 0.0)
