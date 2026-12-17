"""Module: extraction / AI result shapes.
Plain data returned by every AI adapter (Azure OpenAI or the local stand-in).
Scope: SOW steps 1-4
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Classification:
    """What a document is, and how sure the classifier is."""

    # A DocumentKind value.
    kind: str
    # Confidence, 0 to 1.
    confidence: float


@dataclass(frozen=True)
class FieldReading:
    """One field value read from a document."""

    # Field key from schemas.py.
    key: str
    # Value as written in the document; empty when absent.
    value: str
    # Confidence, 0 to 1.
    confidence: float
    # Where it was found, for example "page 1".
    source_hint: str = ""
