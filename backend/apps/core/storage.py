"""Module: core / file storage adapters.
Stores and reads every file the application keeps (attachments, uploads, generated LC packs).
Two adapters with the same methods: local disk for development, Azure Blob Storage in Azure.
Paths are generated here from a hash; a user-supplied file name never becomes a path.
Scope: SOW steps 1-5 (secure document storage)
"""

import hashlib
import re
from pathlib import Path

from apps.core.errors import NotFound, UpstreamFailed

# Characters kept in the readable part of a stored name; everything else becomes "_".
SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]")
# Longest readable name part kept.
NAME_MAX_CHARS = 80


def sha256_of(content: bytes) -> str:
    """Purpose:  Hash file content to spot duplicates and build stored names.
    Inputs:   content - the file bytes.
    Output:   hex SHA-256.
    Errors:   none.
    Security: SHA-256, not MD5 or SHA-1 (OWASP A04).
    Scope:    SOW steps 1-5
    """
    # Stable, collision-resistant fingerprint.
    return hashlib.sha256(content).hexdigest()


def stored_name(folder: str, filename: str, content: bytes) -> str:
    """Purpose:  Build the storage path for a file.
    Inputs:   folder - logical folder, for example "attachments"; filename - original name;
              content - the file bytes.
    Output:   "folder/<hash prefix>/<safe name>".
    Errors:   none.
    Security: OWASP A01 path traversal - the name is cleaned and cannot leave the folder.
    Scope:    SOW steps 1-5
    """
    # Keep only safe characters of the last name part.
    safe = SAFE_NAME.sub("_", Path(filename).name)[-NAME_MAX_CHARS:] or "file"
    # Hash prefix keeps names unique without trusting the sender.
    return f"{folder}/{sha256_of(content)[:16]}/{safe}"


class LocalFileStore:
    """Files on the developer's disk under one root folder."""

    def __init__(self, root: Path) -> None:
        """Purpose:  Remember the root folder.
        Inputs:   root - folder that holds every stored file.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # All paths are resolved under this folder.
        self.root = root.resolve()

    def full_path(self, path: str) -> Path:
        """Purpose:  Turn a stored path into a disk path inside the root.
        Inputs:   path - stored path.
        Output:   absolute disk path.
        Errors:   NotFound when the path would leave the root folder.
        Security: OWASP A01 path traversal guard.
        Scope:    infra
        """
        # Resolve to catch "..".
        target = (self.root / path).resolve()
        # Refuse anything outside the root.
        if self.root not in target.parents:
            # Same error as a missing file.
            raise NotFound(code="FILE_NOT_FOUND", message="The file was not found.")
        # Safe path.
        return target

    def save(self, folder: str, filename: str, content: bytes) -> str:
        """Purpose:  Store a file and return its stored path.
        Inputs:   folder - logical folder; filename - original name; content - bytes.
        Output:   the stored path.
        Errors:   none beyond disk errors.
        Security: path built by stored_name.
        Scope:    SOW steps 1-5
        """
        # Path from the hash and the cleaned name.
        path = stored_name(folder, filename, content)
        # Disk location inside the root.
        target = self.full_path(path)
        # Create the folders on first use.
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write the bytes.
        target.write_bytes(content)
        # Caller keeps the stored path.
        return path

    def read(self, path: str) -> bytes:
        """Purpose:  Read a stored file.
        Inputs:   path - stored path.
        Output:   the file bytes.
        Errors:   NotFound when the file does not exist.
        Security: path checked by full_path.
        Scope:    SOW steps 1-5
        """
        # Disk location inside the root.
        target = self.full_path(path)
        # Missing files raise the typed error.
        if not target.is_file():
            # Same message for every missing file.
            raise NotFound(code="FILE_NOT_FOUND", message="The file was not found.")
        # File content.
        return target.read_bytes()


class BlobFileStore:
    """Files in one Azure Blob Storage container."""

    def __init__(self, connection_string: str, container: str, timeout_seconds: int) -> None:
        """Purpose:  Connect to the Blob container.
        Inputs:   connection_string - from Key Vault; container - container name;
                  timeout_seconds - per-call timeout.
        Output:   none.
        Errors:   none until the first call.
        Security: the connection string is never logged (OWASP A09).
        Scope:    infra
        """
        # Imported here so local development does not need the Azure package loaded.
        from azure.storage.blob import BlobServiceClient  # noqa: PLC0415 - optional adapter dependency

        # Client for the one container this app uses.
        self.container = BlobServiceClient.from_connection_string(connection_string).get_container_client(
            container
        )
        # Per-call timeout.
        self.timeout_seconds = timeout_seconds

    def save(self, folder: str, filename: str, content: bytes) -> str:
        """Purpose:  Upload a file and return its stored path.
        Inputs:   folder - logical folder; filename - original name; content - bytes.
        Output:   the stored path (blob name).
        Errors:   UpstreamFailed when the upload fails.
        Security: path built by stored_name; blob is private (no public access).
        Scope:    SOW steps 1-5
        """
        # Blob name from the hash and the cleaned name.
        path = stored_name(folder, filename, content)
        try:
            # Upload; same content gives the same name, so overwrite is safe.
            self.container.upload_blob(path, content, overwrite=True, timeout=self.timeout_seconds)
        except Exception as error:  # noqa: BLE001 - Azure SDK raises many types; all become one typed error
            # Stop the step with a typed error.
            raise UpstreamFailed(
                code="BLOB_UPLOAD_FAILED", message="The file could not be stored."
            ) from error
        # Caller keeps the stored path.
        return path

    def read(self, path: str) -> bytes:
        """Purpose:  Download a stored file.
        Inputs:   path - stored path (blob name).
        Output:   the file bytes.
        Errors:   UpstreamFailed when the download fails.
        Security: none beyond the private container.
        Scope:    SOW steps 1-5
        """
        try:
            # Download the whole blob; trade documents are small.
            return self.container.download_blob(path, timeout=self.timeout_seconds).readall()
        except Exception as error:  # noqa: BLE001 - Azure SDK raises many types; all become one typed error
            # Stop the step with a typed error.
            raise UpstreamFailed(code="BLOB_READ_FAILED", message="The file could not be read.") from error
