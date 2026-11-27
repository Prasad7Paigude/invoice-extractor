"""In-memory document registry with controlled temporary filesystem storage.

Uploaded PDFs are written with generated identifiers only. User-supplied
filenames are never used as filesystem paths, preventing path traversal.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.core.errors import DocumentNotFoundError, StorageError
from app.schemas.extraction import InvoiceExtraction
from app.schemas.grounding import GroundingReport
from app.schemas.invoice import UploadResponse

_DOCUMENT_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


@dataclass
class StoredDocument:
    document_id: str
    path: Path
    original_filename: str
    result: UploadResponse | None = None
    semantic_extraction: InvoiceExtraction | None = None
    grounding: GroundingReport | None = None
    extraction_model: str | None = None
    extraction_error: str | None = None


class DocumentStore:
    def __init__(self, storage_dir: Path) -> None:
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._documents: dict[str, StoredDocument] = {}
        # A fresh process (e.g. after a Render restart) owns none of the files
        # left in ephemeral storage, so remove them at startup.
        for stale in self.storage_dir.glob("*.pdf"):
            try:
                stale.unlink()
            except OSError:
                pass

    @staticmethod
    def is_valid_document_id(document_id: str) -> bool:
        return bool(_DOCUMENT_ID_PATTERN.fullmatch(document_id))

    def save_bytes(self, data: bytes, original_filename: str) -> StoredDocument:
        # Bound memory and ephemeral disk usage on a long-lived public instance.
        while len(self._documents) >= max(1, settings.max_stored_documents):
            oldest = next(iter(self._documents))
            self.remove(oldest)
        document_id = uuid.uuid4().hex
        path = self.storage_dir / f"{document_id}.pdf"
        try:
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError("Unable to store the uploaded document.") from exc
        document = StoredDocument(
            document_id=document_id,
            path=path,
            original_filename=original_filename,
        )
        self._documents[document_id] = document
        return document

    def get(self, document_id: str) -> StoredDocument:
        if not self.is_valid_document_id(document_id):
            raise DocumentNotFoundError("Document not found.")
        document = self._documents.get(document_id)
        if document is None or not document.path.is_file():
            raise DocumentNotFoundError("Document not found.")
        return document

    def set_result(self, document_id: str, result: UploadResponse) -> None:
        self.get(document_id).result = result

    def set_semantic_result(
        self,
        document_id: str,
        extraction: InvoiceExtraction,
        model: str,
        grounding: GroundingReport | None = None,
    ) -> None:
        """Store a semantic result idempotently and mirror it into the result view."""
        document = self.get(document_id)
        document.semantic_extraction = extraction
        document.grounding = grounding
        document.extraction_model = model
        document.extraction_error = None
        if document.result is not None:
            document.result.semantic_extraction = extraction
            document.result.grounding = grounding
            document.result.extraction_status = "completed"
            document.result.extraction_error = None
            # model is reflected through the extract endpoint response only.

    def set_grounding(self, document_id: str, grounding: GroundingReport) -> None:
        document = self.get(document_id)
        document.grounding = grounding
        if document.result is not None:
            document.result.grounding = grounding

    def set_extraction_error(self, document_id: str, message: str) -> None:
        document = self.get(document_id)
        document.extraction_error = message
        if document.result is not None:
            document.result.extraction_status = "failed"
            document.result.extraction_error = message

    def remove(self, document_id: str) -> None:
        document = self._documents.pop(document_id, None)
        if document is None:
            return
        try:
            document.path.unlink(missing_ok=True)
        except OSError:
            # Best-effort cleanup; the in-memory reference is already removed.
            pass

    def clear(self) -> None:
        """Remove all stored documents and their files (used by tests)."""
        for document_id in list(self._documents):
            self.remove(document_id)


store = DocumentStore(settings.storage_dir)
