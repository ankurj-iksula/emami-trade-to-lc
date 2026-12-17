"""Module: core / composition root for outside services.
The one place that decides which adapter each service uses: the Azure one when its settings are
filled, the local stand-in otherwise. Services receive these objects; they never build their own.
Scope: infra
"""

from functools import cache

from django.conf import settings


def is_filled(config: dict) -> bool:
    """Purpose:  Say whether every value of a settings block is filled.
    Inputs:   config - one settings block, for example settings.GRAPH.
    Output:   True when no value is empty.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # A half-filled block counts as not configured, so the app never calls Azure with bad settings.
    return all(str(value).strip() for value in config.values())


@cache
def file_store():
    """Purpose:  Give the file store: Azure Blob when configured, local disk otherwise.
    Inputs:   none.
    Output:   a BlobFileStore or LocalFileStore.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Imported here to keep start-up light.
    from apps.core.storage import BlobFileStore, LocalFileStore  # noqa: PLC0415 - composition root

    # Blob settings block.
    blob = settings.BLOB_STORAGE
    # Azure when the connection string is set.
    if blob["connection_string"]:
        # Azure Blob Storage.
        return BlobFileStore(
            blob["connection_string"], blob["container"], settings.OUTSIDE_CALL_TIMEOUT_SECONDS
        )
    # Local media folder.
    return LocalFileStore(settings.MEDIA_ROOT)


@cache
def mail_client():
    """Purpose:  Give the mail adapter: Graph when configured, the local mail folder otherwise.
    Inputs:   none.
    Output:   a GraphMailClient or DropFolderMailClient.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Imported here to keep start-up light.
    from apps.mailbox.dropfolder import DropFolderMailClient  # noqa: PLC0415 - composition root
    from apps.mailbox.graph import GraphMailClient  # noqa: PLC0415 - composition root

    # Graph when every value is set.
    if is_filled(settings.GRAPH):
        # Shared mailbox in Microsoft 365.
        return GraphMailClient(settings.GRAPH, settings.OUTSIDE_CALL_TIMEOUT_SECONDS)
    # Local folder.
    return DropFolderMailClient(settings.MAIL_DROP_DIR)


@cache
def ai_client():
    """Purpose:  Give the AI adapter: Azure OpenAI when configured, the local stand-in otherwise.
    Inputs:   none.
    Output:   an AzureOpenAIClient or LocalAIClient.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Imported here to keep start-up light.
    from apps.extraction.azure_ai import AzureOpenAIClient  # noqa: PLC0415 - composition root
    from apps.extraction.local_ai import LocalAIClient  # noqa: PLC0415 - composition root

    # Azure when every value is set.
    if is_filled(settings.AZURE_OPENAI):
        # Azure OpenAI.
        return AzureOpenAIClient(settings.AZURE_OPENAI, settings.OUTSIDE_CALL_TIMEOUT_SECONDS)
    # Local stand-in.
    return LocalAIClient()


@cache
def document_reader():
    """Purpose:  Give the document reader, with OCR when Document Intelligence is configured.
    Inputs:   none.
    Output:   a DocumentReader.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Imported here to keep start-up light.
    from apps.extraction.azure_ai import DocumentIntelligenceClient  # noqa: PLC0415 - composition root
    from apps.extraction.readers import DocumentReader  # noqa: PLC0415 - composition root

    # OCR only when every value is set.
    ocr = (
        DocumentIntelligenceClient(settings.DOCUMENT_INTELLIGENCE, settings.OUTSIDE_CALL_TIMEOUT_SECONDS)
        if is_filled(settings.DOCUMENT_INTELLIGENCE)
        else None
    )
    # Reader with or without OCR.
    return DocumentReader(ocr)
