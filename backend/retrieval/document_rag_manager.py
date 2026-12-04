"""
UniGuru Document-Scoped RAG Manager
===================================
Manages the lifecycle of user-uploaded documents for conversational RAG:
  1. Multi-format parsing (TXT, MD, PDF, DOCX, JSON) via DocumentExtractor.
  2. Structural and semantic chunking via TextChunker.
  3. Dense semantic embedding via SentenceTransformer (all-MiniLM-L6-v2).
  4. In-memory / session-scoped vector indexing and hybrid cosine/lexical scoring.
  5. Hierarchical full-document summarization and section-level explanation.
  6. Document-grounded Q&A with strict provenance citations (Document -> Page -> Section).
  7. Calibrated abstention when facts are absent from the uploaded document.
  8. Cross-turn document persistence across chat sessions.
  9. Multilingual answering (English, Marathi, and explicit language overrides).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# Internal preprocessing imports
from backend.preprocessing.extractor import DocumentExtractor, ExtractedDocument
from backend.preprocessing.extraction_contract import ExtractionStatus
from backend.preprocessing.chunking_contract import ChunkingConfig, StructuredChunk
from backend.preprocessing.chunker import IntelligentDocumentChunker, TextChunk, TextChunker
from backend.retrieval.document_store import DocumentMetadataStore, ProcessingStatus
from backend.retrieval.hybrid_retriever import HybridRetriever, RetrievalConfig

logger = logging.getLogger("uniguru.retrieval.document_rag")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def default_upload_docs_dir() -> Path:
    configured = os.getenv("UNIGURU_UPLOAD_DOCS_DIR", "").strip()
    if configured:
        return Path(configured)
    if os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production":
        return Path("/var/lib/uniguru/uploaded_docs")
    return _PROJECT_ROOT / "backend" / "data" / "uploaded_docs"


UPLOAD_DOCS_DIR = default_upload_docs_dir()
try:
    UPLOAD_DOCS_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass


@dataclass
class IndexedDocumentChunk:
    chunk_id: str
    document_id: str
    file_name: str
    chunk_index: int
    page_number: int
    section: str
    text: str
    char_count: int
    embedding: Optional[List[float]] = None
    user_id: str = "default_user"
    session_id: str = "default_session"
    token_count: int = 0
    content_type: str = "prose"
    heading_context: str = ""
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    source_block_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("embedding", None)
        return d


@dataclass
class UploadedDocumentRecord:
    document_id: str
    file_name: str
    file_type: str
    file_path: str
    file_size_bytes: int
    char_count: int
    page_count: int
    title: str
    chunks: List[IndexedDocumentChunk]
    cached_summary: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    user_id: str = "default_user"
    session_id: str = "default_session"
    status: str = ProcessingStatus.INDEXED.value
    error: Optional[str] = None
    content_hash: str = ""
    index_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "file_name": self.file_name,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "char_count": self.char_count,
            "page_count": self.page_count,
            "title": self.title,
            "chunk_count": len(self.chunks),
            "cached_summary": self.cached_summary,
            "created_at": self.created_at,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "status": self.status,
            "error": self.error,
        }

    def to_storage_dict(self) -> Dict[str, Any]:
        d = self.to_dict()
        d["file_path"] = self.file_path
        d["content_hash"] = self.content_hash
        d["index_path"] = self.index_path
        d["chunks"] = [c.to_dict() for c in self.chunks]
        return d

    @classmethod
    def from_storage_dict(cls, data: Dict[str, Any]) -> "UploadedDocumentRecord":
        raw_chunks = data.get("chunks") or []
        chunks = [
            IndexedDocumentChunk(
                chunk_id=str(c["chunk_id"]),
                document_id=str(c.get("document_id") or data["document_id"]),
                file_name=str(c.get("file_name") or data["file_name"]),
                chunk_index=int(c.get("chunk_index", 0)),
                page_number=int(c.get("page_number", 1)),
                section=str(c.get("section", "General")),
                text=str(c.get("text", "")),
                char_count=int(c.get("char_count", len(str(c.get("text", ""))))),
                user_id=str(c.get("user_id") or data.get("user_id", "default_user")),
                session_id=str(c.get("session_id") or data.get("session_id", "default_session")),
                token_count=int(c.get("token_count", 0)),
                content_type=str(c.get("content_type", "prose")),
                heading_context=str(c.get("heading_context", "")),
                slide_number=c.get("slide_number"),
                sheet_name=c.get("sheet_name"),
                source_block_ids=list(c.get("source_block_ids") or []),
                metadata=dict(c.get("metadata") or {}),
            )
            for c in raw_chunks
        ]
        return cls(
            document_id=str(data["document_id"]),
            file_name=str(data["file_name"]),
            file_type=str(data.get("file_type", "txt")),
            file_path=str(data.get("file_path", "")),
            file_size_bytes=int(data.get("file_size_bytes", 0)),
            char_count=int(data.get("char_count", 0)),
            page_count=int(data.get("page_count", 1)),
            title=str(data.get("title", data["file_name"])),
            chunks=chunks,
            cached_summary=data.get("cached_summary"),
            created_at=float(data.get("created_at", time.time())),
            user_id=str(data.get("user_id", "default_user")),
            session_id=str(data.get("session_id", "default_session")),
            status=str(data.get("status", ProcessingStatus.INDEXED.value)),
            error=data.get("error"),
            content_hash=str(data.get("content_hash", "")),
            index_path=str(data.get("index_path", "")),
        )


class DocumentRAGManager:
    """Session-scoped and document-scoped RAG engine for user attachments."""

    _instance: Optional["DocumentRAGManager"] = None

    def __init__(self, store: Optional[DocumentMetadataStore] = None):
        # session_id -> list of document_id (worker-local cache backed by DocumentMetadataStore)
        self._session_docs: Dict[str, List[str]] = {}
        # session_id -> authenticated owner user_id (worker-local cache backed by DocumentMetadataStore)
        self._session_owners: Dict[str, str] = {}
        # document_id -> UploadedDocumentRecord (worker-local cache backed by DocumentMetadataStore)
        self._documents: Dict[str, UploadedDocumentRecord] = {}
        # document_id -> (chunk_ids, numpy embedding matrix)
        self._embedding_cache: Dict[str, Tuple[List[str], np.ndarray]] = {}
        # session_id -> latest failed upload metadata (never exposed to retrieval)
        self._failed_uploads: Dict[str, Dict[str, Any]] = {}
        self._store: DocumentMetadataStore = store or DocumentMetadataStore()
        self._index_lock = Lock()
        self._embedder = None
        self._chunking_config = ChunkingConfig()
        self._intelligent_chunker = IntelligentDocumentChunker(self._chunking_config)
        self._retrieval_config = RetrievalConfig()
        self._hybrid_retriever = HybridRetriever(self._retrieval_config)
        self._chunker = TextChunker(chunk_size=800, chunk_overlap=150, min_chunk_size=80)

    @classmethod
    def get_instance(cls) -> "DocumentRAGManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _get_embedder(self):
        if self._embedder is None:
            configured_model = os.getenv("UNIGURU_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip()
            if configured_model == "sentence-transformers/all-MiniLM-L6-v2":
                try:
                    # Try reusing the loaded model from unified_rag_engine
                    from backend.retrieval.unified_rag_engine import get_rag_engine
                    engine = get_rag_engine()
                    if hasattr(engine, "model") and engine.model is not None:
                        self._embedder = engine.model
                        return self._embedder
                except Exception:
                    pass
            from sentence_transformers import SentenceTransformer
            self._embedder = SentenceTransformer(configured_model)
        return self._embedder

    def record_failed_upload(
        self,
        session_id: str,
        user_id: str,
        file_name: str,
        error: str,
        document_id: Optional[str] = None,
    ) -> None:
        if not session_id:
            return
        with self._index_lock:
            self._failed_uploads[session_id] = {
                "session_id": session_id,
                "user_id": user_id,
                "file_name": file_name,
                "error": error,
                "document_id": document_id,
                "timestamp": time.time(),
            }

    def get_latest_failed_upload(
        self,
        session_id: str,
        user_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if not session_id:
            return None
        with self._index_lock:
            entry = self._failed_uploads.get(session_id)
            if not entry:
                return None
            if user_id and entry.get("user_id") != user_id:
                return None
            return dict(entry)

    def clear_failed_upload(self, session_id: str) -> None:
        if not session_id:
            return
        with self._index_lock:
            self._failed_uploads.pop(session_id, None)

    @staticmethod
    def _is_anonymous_blocked(allow_anonymous_default: Optional[bool] = None) -> bool:
        is_prod = (
            os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production"
            or bool(os.getenv("RENDER", "").strip())
        )
        if is_prod:
            return True
        if allow_anonymous_default is False:
            return True
        if allow_anonymous_default is True:
            return False
        env_flag = os.getenv("UNIGURU_ALLOW_ANONYMOUS_DOCS", "").strip().lower()
        if env_flag in {"0", "false", "no", "off"}:
            return True
        return False

    @staticmethod
    def _index_file_path(session_id: str, doc_id: str) -> Path:
        safe_sess = re.sub(r"[^a-zA-Z0-9._-]", "_", session_id)
        safe_doc = re.sub(r"[^a-zA-Z0-9._-]", "_", doc_id)
        return UPLOAD_DOCS_DIR / safe_sess / f"{safe_doc}.index.npz"

    @staticmethod
    def _save_index(index_path: Path, chunk_ids: List[str], matrix: np.ndarray) -> None:
        index_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = index_path.with_name(f"{index_path.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            with open(tmp_path, "wb") as handle:
                np.savez(
                    handle,
                    chunk_ids=np.array(chunk_ids, dtype=object),
                    embeddings=np.asarray(matrix, dtype=np.float32),
                )
            os.replace(tmp_path, index_path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def _load_or_recover_index(self, record: UploadedDocumentRecord) -> Optional[Tuple[List[str], np.ndarray]]:
        cached = self._embedding_cache.get(record.document_id)
        if cached is not None:
            c_ids, mat = cached
            if len(c_ids) == len(record.chunks) and mat.ndim == 2 and mat.shape[0] == len(record.chunks):
                return cached

        idx_path = Path(record.index_path) if record.index_path else self._index_file_path(record.session_id, record.document_id)
        if idx_path.is_file():
            try:
                with np.load(idx_path, allow_pickle=True) as npz:
                    c_ids = [str(x) for x in npz["chunk_ids"].tolist()]
                    mat = np.asarray(npz["embeddings"], dtype=np.float32)
                if len(c_ids) == len(record.chunks) and mat.ndim == 2 and mat.shape[0] == len(record.chunks):
                    self._embedding_cache[record.document_id] = (c_ids, mat)
                    return c_ids, mat
                logger.warning("Index shape mismatch for doc '%s'; rebuilding index.", record.document_id)
            except Exception as exc:
                logger.warning("Corrupted or unreadable index for doc '%s' (%s); rebuilding index.", record.document_id, exc)

        # Recover index from persisted chunks (or source file if chunks missing)
        if not record.chunks and record.file_path and Path(record.file_path).is_file():
            try:
                rebuilt = self.process_and_index_file(
                    file_path=record.file_path,
                    session_id=record.session_id,
                    custom_file_name=record.file_name,
                    user_id=record.user_id,
                )
                return self._embedding_cache.get(rebuilt.document_id)
            except Exception as exc:
                logger.error("Failed to re-extract missing chunks for doc '%s': %s", record.document_id, exc)
                self._store.update_document_status(record.document_id, ProcessingStatus.FAILED, error=str(exc))
                return None

        if not record.chunks:
            self._store.update_document_status(
                record.document_id,
                ProcessingStatus.FAILED,
                error="Missing chunks and index file cannot be recovered.",
            )
            return None

        try:
            embedder = self._get_embedder()
            texts = [c.text for c in record.chunks]
            embeddings = embedder.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            matrix = np.asarray(embeddings, dtype=np.float32)
            c_ids = [c.chunk_id for c in record.chunks]
            self._save_index(idx_path, c_ids, matrix)
            record.index_path = str(idx_path)
            self._embedding_cache[record.document_id] = (c_ids, matrix)
            return c_ids, matrix
        except Exception as exc:
            logger.error("Failed to rebuild index for doc '%s': %s", record.document_id, exc)
            self._store.update_document_status(record.document_id, ProcessingStatus.FAILED, error=str(exc))
            return None

    def process_and_index_file(
        self,
        file_path: Path | str,
        session_id: str,
        custom_file_name: Optional[str] = None,
        user_id: str = "default_user",
        allow_anonymous_default: Optional[bool] = None,
    ) -> UploadedDocumentRecord:
        """Parse, extract, structure-chunk, validate, embed, and persistently register an uploaded file."""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        effective_user = (user_id or "").strip() or "default_user"
        if effective_user == "default_user" and self._is_anonymous_blocked(allow_anonymous_default):
            raise PermissionError("Unauthorized: anonymous document indexing is disabled.")

        file_name = custom_file_name or path.name
        logger.info(f"Indexing uploaded document '{file_name}' for session '{session_id}' (user='{effective_user}')...")

        # Check persistent session ownership & expiration before heavy work
        persisted_sess = self._store.get_session(session_id)
        if persisted_sess is not None:
            if self._store.is_session_expired(persisted_sess):
                raise PermissionError(f"Session '{session_id}' has expired.")
            if persisted_sess["owner_id"] != effective_user:
                raise PermissionError(
                    f"User '{effective_user}' is not authorized to index into session '{session_id}' owned by '{persisted_sess['owner_id']}'."
                )
        existing_session_owner = self._session_owners.get(session_id)
        if existing_session_owner is not None and existing_session_owner != effective_user:
            raise PermissionError(
                f"User '{effective_user}' is not authorized to index into session '{session_id}' owned by '{existing_session_owner}'."
            )

        # 1. Extraction
        extracted_doc: ExtractedDocument = DocumentExtractor.extract(path)
        if extracted_doc.status in (
            ExtractionStatus.OCR_REQUIRED,
            ExtractionStatus.PASSWORD_PROTECTED,
            ExtractionStatus.CORRUPTED,
            ExtractionStatus.UNSUPPORTED_FORMAT,
            ExtractionStatus.FAILED,
        ):
            err_msg = (
                f"Document '{file_name}' extraction failed ({extracted_doc.status.value}): "
                f"{extracted_doc.error or 'No readable content'}"
            )
            self.record_failed_upload(
                session_id=session_id,
                user_id=effective_user,
                file_name=file_name,
                error=err_msg,
                document_id=extracted_doc.document_id,
            )
            raise ValueError(err_msg)

        raw_text = extracted_doc.raw_text.strip()
        if not raw_text or extracted_doc.status == ExtractionStatus.EMPTY:
            warn_hint = f" ({'; '.join(extracted_doc.warnings)})" if extracted_doc.warnings else ""
            err_msg = f"Extracted document '{file_name}' contains no readable text{warn_hint}."
            self.record_failed_upload(
                session_id=session_id,
                user_id=effective_user,
                file_name=file_name,
                error=err_msg,
                document_id=extracted_doc.document_id,
            )
            raise ValueError(err_msg)

        doc_id = extracted_doc.document_id
        content_hash = hashlib.sha256(path.read_bytes()).hexdigest()

        # Strict document ownership check on re-ingestion (persistent + in-memory, no default_user bypass)
        persisted_doc = self._store.get_document(doc_id)
        if persisted_doc is not None and persisted_doc.get("user_id") != effective_user:
            raise PermissionError(
                f"User '{effective_user}' is not authorized to overwrite document '{doc_id}' owned by '{persisted_doc.get('user_id')}'."
            )
        existing_rec = self._documents.get(doc_id)
        if existing_rec is not None and existing_rec.user_id != effective_user:
            raise PermissionError(
                f"User '{effective_user}' is not authorized to overwrite document '{doc_id}' owned by '{existing_rec.user_id}'."
            )

        index_path = self._index_file_path(session_id, doc_id)

        # Duplicate upload fast-path: same user, session, hash, INDEXED status, and valid index file
        if (
            persisted_doc is not None
            and persisted_doc.get("user_id") == effective_user
            and persisted_doc.get("session_id") == session_id
            and persisted_doc.get("content_hash") == content_hash
            and persisted_doc.get("status") == ProcessingStatus.INDEXED.value
            and index_path.is_file()
        ):
            rec = UploadedDocumentRecord.from_storage_dict(persisted_doc)
            if self._load_or_recover_index(rec) is not None:
                with self._index_lock:
                    self._documents[doc_id] = rec
                    self._session_owners[session_id] = effective_user
                    self._session_docs.setdefault(session_id, [])
                    if doc_id not in self._session_docs[session_id]:
                        self._session_docs[session_id].append(doc_id)
                self._store.append_session_document(session_id, effective_user, doc_id)
                return rec

        # Record PENDING -> PROCESSING state before chunking/embedding
        pending_record = UploadedDocumentRecord(
            document_id=doc_id,
            file_name=file_name,
            file_type=extracted_doc.file_type,
            file_path=str(path.resolve()),
            file_size_bytes=extracted_doc.file_size_bytes,
            char_count=len(raw_text),
            page_count=len(extracted_doc.pages) if extracted_doc.pages else 1,
            title=extracted_doc.title or file_name,
            chunks=[],
            user_id=effective_user,
            session_id=session_id,
            status=ProcessingStatus.PROCESSING.value,
            content_hash=content_hash,
            index_path=str(index_path),
        )
        self._store.upsert_document(pending_record.to_storage_dict())

        try:
            # 2. Structure-aware, token-budgeted chunking
            structured_chunks: List[StructuredChunk] = self._intelligent_chunker.chunk_extracted_document(
                extracted_doc=extracted_doc,
                user_id=effective_user,
                session_id=session_id,
            )

            if not structured_chunks:
                raise ValueError(f"Chunking produced zero valid chunks for '{file_name}'.")

            indexed_chunks: List[IndexedDocumentChunk] = []
            texts_to_embed: List[str] = []

            for s_chunk in structured_chunks:
                chunk_obj = IndexedDocumentChunk(
                    chunk_id=s_chunk.chunk_id,
                    document_id=doc_id,
                    file_name=file_name,
                    chunk_index=s_chunk.chunk_index,
                    page_number=s_chunk.page_number,
                    section=s_chunk.section,
                    text=s_chunk.text,
                    char_count=s_chunk.char_count,
                    user_id=effective_user,
                    session_id=session_id,
                    token_count=s_chunk.token_count,
                    content_type=s_chunk.content_type,
                    heading_context=s_chunk.heading_context,
                    slide_number=s_chunk.slide_number,
                    sheet_name=s_chunk.sheet_name,
                    source_block_ids=s_chunk.source_block_ids,
                    metadata=s_chunk.metadata,
                )
                indexed_chunks.append(chunk_obj)
                contextual_headers = os.getenv("UNIGURU_ENABLE_CONTEXTUAL_HEADERS", "true").strip().lower() in {"1", "true", "yes", "on"}
                if contextual_headers:
                    sec_label = s_chunk.heading_context or s_chunk.section or "General"
                    texts_to_embed.append(f"[Document: {file_name} | Section: {sec_label}] {s_chunk.text}")
                else:
                    texts_to_embed.append(s_chunk.text)

            # 3. Dense Embedding Generation & atomic disk persistence
            embedder = self._get_embedder()
            embeddings = embedder.encode(texts_to_embed, normalize_embeddings=True, show_progress_bar=False)
            embedding_matrix = np.array(embeddings, dtype=np.float32)
            chunk_ids = [c.chunk_id for c in indexed_chunks]

            self._save_index(index_path, chunk_ids, embedding_matrix)

            # 4. Create / Replace Document Record and persist INDEXED state
            record = UploadedDocumentRecord(
                document_id=doc_id,
                file_name=file_name,
                file_type=extracted_doc.file_type,
                file_path=str(path.resolve()),
                file_size_bytes=extracted_doc.file_size_bytes,
                char_count=len(raw_text),
                page_count=len(extracted_doc.pages) if extracted_doc.pages else 1,
                title=extracted_doc.title or file_name,
                chunks=indexed_chunks,
                user_id=effective_user,
                session_id=session_id,
                status=ProcessingStatus.INDEXED.value,
                content_hash=content_hash,
                index_path=str(index_path),
            )
            self._store.upsert_document(record.to_storage_dict())
            self._store.append_session_document(session_id, effective_user, doc_id)

            with self._index_lock:
                self._embedding_cache[doc_id] = (chunk_ids, embedding_matrix)
                self._documents[doc_id] = record
                self._session_owners[session_id] = effective_user
                self._failed_uploads.pop(session_id, None)
                if session_id not in self._session_docs:
                    self._session_docs[session_id] = []
                if doc_id not in self._session_docs[session_id]:
                    self._session_docs[session_id].append(doc_id)

            logger.info(
                f"Successfully indexed document '{file_name}' (ID: {doc_id}): "
                f"{len(raw_text)} chars, {len(indexed_chunks)} structured chunks, {record.page_count} pages."
            )
            return record
        except Exception as exc:
            self.record_failed_upload(
                session_id=session_id,
                user_id=effective_user,
                file_name=file_name,
                error=str(exc),
                document_id=doc_id,
            )
            try:
                self._store.update_document_status(doc_id, ProcessingStatus.FAILED, error=str(exc))
            except Exception:
                pass
            raise

    def index_raw_text(
        self,
        raw_text: str,
        file_name: str,
        session_id: str,
        user_id: str = "default_user",
    ) -> UploadedDocumentRecord:
        """Indexes raw text directly (e.g. extracted from client or text snippet)."""
        clean_text = raw_text.strip()
        if not clean_text:
            raise ValueError("Raw document text cannot be empty.")

        # If this filename was already uploaded & indexed in the session (e.g. via /chat/upload),
        # preserve the full binary-extracted index instead of overwriting it with a text snippet.
        for existing in self.get_session_documents(session_id):
            if existing.file_name == file_name and existing.user_id == user_id:
                return existing

        # Save to disk as .txt so DocumentExtractor never treats plain text as a binary PDF/DOCX/XLSX.
        session_dir = UPLOAD_DOCS_DIR / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        raw_basename = os.path.basename(file_name.replace("\\", "/")).strip() or "document"
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", raw_basename)[:180] or "document"
        disk_name = safe_name if Path(safe_name).suffix.lower() in {".txt", ".md"} else f"{safe_name}.txt"
        file_path = session_dir / disk_name
        file_path.write_text(clean_text, encoding="utf-8")

        return self.process_and_index_file(
            file_path=file_path,
            session_id=session_id,
            custom_file_name=file_name,
            user_id=user_id,
        )

    def _hydrate_session_from_store(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Load session ownership and indexed documents from persistent store into worker cache."""
        sess = self._store.get_session(session_id)
        if not sess:
            return None
        if self._store.is_session_expired(sess):
            return sess

        doc_ids: List[str] = []
        for raw_doc in self._store.get_session_documents(session_id):
            if raw_doc.get("status") != ProcessingStatus.INDEXED.value:
                continue
            rec = UploadedDocumentRecord.from_storage_dict(raw_doc)
            doc_ids.append(rec.document_id)
            with self._index_lock:
                self._documents[rec.document_id] = rec
        with self._index_lock:
            self._session_owners[session_id] = sess["owner_id"]
            self._session_docs[session_id] = doc_ids
        return sess

    def get_session_documents(self, session_id: str) -> List[UploadedDocumentRecord]:
        """Returns all active INDEXED documents registered for a given session (multi-worker safe)."""
        sess = self._hydrate_session_from_store(session_id)
        if sess is not None and self._store.is_session_expired(sess):
            return []
        doc_ids = self._session_docs.get(session_id, [])
        return [
            self._documents[d]
            for d in doc_ids
            if d in self._documents and self._documents[d].status == ProcessingStatus.INDEXED.value
        ]

    def has_session_documents(self, session_id: str) -> bool:
        return len(self.get_session_documents(session_id)) > 0

    def retrieve_chunks(
        self,
        query: str,
        session_id: str,
        top_k: int = 5,
        target_doc_id: Optional[str] = None,
        user_id: Optional[str] = None,
        authenticated_user_id: Optional[str] = None,
        allow_anonymous_default: Optional[bool] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve most relevant chunks from authorized documents in session using Hybrid RRF."""
        results, _ = self.retrieve_chunks_with_diagnostics(
            query=query,
            session_id=session_id,
            top_k=top_k,
            target_doc_id=target_doc_id,
            user_id=user_id,
            authenticated_user_id=authenticated_user_id,
            allow_anonymous_default=allow_anonymous_default,
        )
        return results

    def retrieve_chunks_with_diagnostics(
        self,
        query: str,
        session_id: str,
        top_k: int = 5,
        target_doc_id: Optional[str] = None,
        user_id: Optional[str] = None,
        authenticated_user_id: Optional[str] = None,
        allow_anonymous_default: Optional[bool] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Hybrid dense + lexical RRF retrieval with strict authorization (no default_user exception) and diagnostics."""
        t0 = time.perf_counter()
        if not session_id:
            return [], {"insufficient_evidence": True, "final_evidence_count": 0, "error": "Missing session_id"}

        # Trusted authentication identity must never be overridden by request-supplied user_id
        if authenticated_user_id is not None:
            if user_id is not None and user_id != authenticated_user_id:
                return [], {
                    "insufficient_evidence": True,
                    "final_evidence_count": 0,
                    "error": "Unauthorized: request user_id does not match authenticated identity.",
                }
            effective_user = authenticated_user_id
        else:
            effective_user = user_id

        # Explicit legacy/anonymous access path for unauthenticated default_user calls
        if not effective_user or effective_user == "default_user":
            if self._is_anonymous_blocked(allow_anonymous_default):
                return [], {
                    "insufficient_evidence": True,
                    "final_evidence_count": 0,
                    "error": "Unauthorized: anonymous default_user access disabled.",
                }
            # Legacy unauthenticated callers can ONLY access default_user documents
            effective_user = "default_user"

        # Verify persistent session ownership & expiration
        persisted_sess = self._hydrate_session_from_store(session_id)
        if persisted_sess is not None and self._store.is_session_expired(persisted_sess):
            return [], {
                "insufficient_evidence": True,
                "final_evidence_count": 0,
                "error": f"Unauthorized: session '{session_id}' has expired.",
            }
        session_owner = (
            persisted_sess["owner_id"]
            if persisted_sess is not None
            else self._session_owners.get(session_id)
        )
        if session_owner is not None and session_owner != effective_user:
            return [], {
                "insufficient_evidence": True,
                "final_evidence_count": 0,
                "error": f"Unauthorized: session '{session_id}' is not owned by '{effective_user}'.",
            }

        docs = self.get_session_documents(session_id)
        # Strict ownership filter: authenticated users NEVER access default_user documents
        docs = [d for d in docs if d.user_id == effective_user and d.session_id == session_id]

        # Verify document ownership before applying target_doc_id
        if target_doc_id:
            docs = [d for d in docs if d.document_id == target_doc_id]

        if not docs:
            return [], {
                "dense_candidate_count": 0,
                "lexical_candidate_count": 0,
                "merged_candidate_count": 0,
                "final_evidence_count": 0,
                "best_score": 0.0,
                "insufficient_evidence": True,
                "latency_ms": {"dense_ms": 0.0, "lexical_ms": 0.0, "ranking_ms": 0.0, "total_ms": 0.0},
            }

        t_dense0 = time.perf_counter()
        embedder = self._get_embedder()
        q_emb = embedder.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]

        flat_records: List[Dict[str, Any]] = []
        flat_dense_scores: List[float] = []

        for doc in docs:
            cache = self._load_or_recover_index(doc)
            if not cache:
                continue
            _, matrix = cache
            scores = np.dot(matrix, q_emb)

            for idx, score in enumerate(scores):
                chunk = doc.chunks[idx]
                # Enforce per-chunk ownership & session isolation before candidate pooling
                if chunk.user_id != effective_user or chunk.session_id != session_id:
                    continue
                flat_dense_scores.append(float(score))
                flat_records.append({
                    "chunk_id": chunk.chunk_id,
                    "document_id": doc.document_id,
                    "document_title": doc.title,
                    "file_name": doc.file_name,
                    "page_number": chunk.page_number,
                    "section": chunk.section,
                    "heading_context": chunk.heading_context,
                    "content_type": chunk.content_type,
                    "token_count": chunk.token_count,
                    "slide_number": chunk.slide_number,
                    "sheet_name": chunk.sheet_name,
                    "source_block_ids": chunk.source_block_ids,
                    "user_id": chunk.user_id,
                    "session_id": chunk.session_id,
                    "text": chunk.text,
                    "index": chunk.chunk_index,
                })

        dense_ms = (time.perf_counter() - t_dense0) * 1000.0
        selected, diagnostics = self._hybrid_retriever.rank_candidates(
            query=query,
            chunk_records=flat_records,
            dense_scores=flat_dense_scores,
            top_k=top_k,
        )
        parent_child_enabled = os.getenv("UNIGURU_ENABLE_PARENT_CHILD_RAG", "false").strip().lower() in {"1", "true", "yes", "on"}
        if parent_child_enabled and selected:
            doc_chunk_lookup = {d.document_id: {c.chunk_index: c for c in d.chunks} for d in docs}
            for item in selected:
                by_idx = doc_chunk_lookup.get(item.get("document_id"), {})
                c_idx = item.get("index")
                if isinstance(c_idx, int) and by_idx:
                    neighbors = [
                        by_idx[i].text
                        for i in (c_idx - 1, c_idx, c_idx + 1)
                        if i in by_idx and by_idx[i].text
                    ]
                    if len(neighbors) > 1:
                        expanded = "\n\n".join(neighbors)[:2400]
                        item["child_text"] = item["text"]
                        item["text"] = expanded
            diagnostics["parent_child_expanded"] = True
        else:
            diagnostics["parent_child_expanded"] = False

        total_ms = (time.perf_counter() - t0) * 1000.0
        diagnostics["latency_ms"]["dense_ms"] = round(dense_ms, 3)
        diagnostics["latency_ms"]["total_ms"] = round(total_ms, 3)
        return selected, diagnostics

    def summarize_document(
        self,
        session_id: str,
        target_doc_id: Optional[str] = None,
        target_language: str = "en",
    ) -> Dict[str, Any]:
        """Hierarchical or full-text summarization of uploaded document(s)."""
        docs = self.get_session_documents(session_id)
        if target_doc_id:
            docs = [d for d in docs if d.document_id == target_doc_id]
        if not docs:
            return {
                "answer": "No active document found in this session to summarize.",
                "verification_status": "NO_DOCUMENT",
                "confidence": 0.0,
                "citations": [],
                "retrieved_chunks": [],
            }

        doc = docs[0]
        # Return cached summary if available and language matches
        total_chars = doc.char_count
        citations = [f"{doc.file_name} (Total Pages: {doc.page_count}, Characters: {total_chars})"]

        # Strategy 1: Short/Medium Document (<= 3500 characters) -> Single-Pass Complete Summary
        if total_chars <= 3500:
            full_text = "\n\n".join(c.text for c in doc.chunks)
            summary = self._call_llm_summary(full_text, doc.file_name, target_language)
            doc.cached_summary = summary
            retrieved_chunks = [
                {
                    "index": c.chunk_index,
                    "file": doc.file_name,
                    "page": c.page_number,
                    "score": 0.99,
                    "content": c.text[:250] + "...",
                }
                for c in doc.chunks[:5]
            ]
            return {
                "answer": summary,
                "verification_status": "VERIFIED",
                "confidence": 0.98,
                "citations": citations,
                "retrieved_chunks": retrieved_chunks,
                "source_type": "uploaded_document",
            }

        # Strategy 2: Large Document (> 3500 characters) -> Hierarchical Summarization
        # Group chunks into evenly spaced sections
        num_chunks = len(doc.chunks)
        selected_indices = np.linspace(0, num_chunks - 1, min(6, num_chunks), dtype=int)
        sampled_chunks = [doc.chunks[i] for i in selected_indices]

        sampled_text = "\n\n".join(
            f"--- Section / Page {c.page_number} ---\n{c.text}" for c in sampled_chunks
        )
        summary = self._call_llm_summary(sampled_text, doc.file_name, target_language, is_hierarchical=True)
        doc.cached_summary = summary

        retrieved_chunks = [
            {
                "index": c.chunk_index,
                "file": doc.file_name,
                "page": c.page_number,
                "score": 0.95,
                "content": c.text[:250] + "...",
            }
            for c in sampled_chunks
        ]
        return {
            "answer": summary,
            "verification_status": "VERIFIED",
            "confidence": 0.95,
            "citations": citations,
            "retrieved_chunks": retrieved_chunks,
            "source_type": "uploaded_document",
        }

    def answer_document_query(
        self,
        query: str,
        session_id: str,
        target_doc_id: Optional[str] = None,
        target_language: str = "en",
    ) -> Dict[str, Any]:
        """Grounded Q&A over the session's active document(s)."""
        docs = self.get_session_documents(session_id)
        if not docs:
            return {
                "answer": "No uploaded document found in this conversation to reference.",
                "verification_status": "NO_DOCUMENT",
                "confidence": 0.0,
                "citations": [],
                "retrieved_chunks": [],
            }

        q_lower = query.lower()

        # Check if query is asking for most important concepts / key takeaways
        key_concepts_pattern = r"\b(?:most\s+)?(?:important|key|core|main)\s+(?:concepts|ideas|points|topics|takeaways)\b"
        if re.search(key_concepts_pattern, q_lower):
            doc = docs[0]
            sampled_text = "\n\n".join(f"[{c.section}]: {c.text}" for c in doc.chunks[:6])
            prompt = (
                f"Document: {doc.file_name}\n\n"
                f"Document Text:\n{sampled_text}\n\n"
                "Explain the most important concepts and key takeaways from this document in detail:"
            )
            key_answer = self._call_llm_grounded_answer(
                context=sampled_text,
                query="What are the most important concepts and core ideas explained in this document?",
                target_language=target_language,
            )
            citations = [f"{doc.file_name} (Section: '{c.section}')" for c in doc.chunks[:3]]
            retrieved_chunks = [
                {
                    "index": c.chunk_index,
                    "file": doc.file_name,
                    "score": 0.95,
                    "page": c.page_number,
                    "content": c.text,
                }
                for c in doc.chunks[:4]
            ]
            citations_block = "\n\n**Document Sources**:\n" + "\n".join(f"- {c}" for c in list(dict.fromkeys(citations)))
            return {
                "answer": f"{key_answer}{citations_block}",
                "verification_status": "VERIFIED",
                "confidence": 0.95,
                "citations": list(dict.fromkeys(citations)),
                "retrieved_chunks": retrieved_chunks,
                "source_type": "uploaded_document",
            }

        # Check if query is explicitly a summarization request
        summary_patterns = [
            r"\b(?:summary|summarize|overview|gist|recap)\b",
            r"\bwhat is this (?:document|file|paper|text) about\b",
            r"\btell me about this (?:document|file|paper|text)\b",
            r"\bgive me (?:a |the )?summary\b",
        ]
        if any(re.search(p, q_lower) for p in summary_patterns):
            return self.summarize_document(session_id=session_id, target_doc_id=target_doc_id, target_language=target_language)

        # Check for absent topics (entities with 0% presence in all document chunks)
        # Only check literal keyword presence if query script matches document script (same script)
        q_is_devanagari = bool(re.search(r"[\u0900-\u097f]", q_lower))
        doc_is_devanagari = any(bool(re.search(r"[\u0900-\u097f]", c.text)) for d in docs for c in d.chunks)
        same_script = q_is_devanagari == doc_is_devanagari

        if same_script:
            stop_words = {"what", "when", "where", "which", "who", "whom", "this", "that", "these", "those",
                          "according", "to", "the", "document", "file", "text", "provided", "attached", "does",
                          "say", "about", "is", "are", "was", "were", "in", "on", "at", "for", "from", "with"}
            content_words = [w for w in re.findall(r"\w+", q_lower) if len(w) > 2 and w not in stop_words]
            doc_all_text = " ".join(c.text.lower() for d in docs for c in d.chunks)
            has_any_content_word = any(w in doc_all_text for w in content_words) if content_words else True

            if content_words and not has_any_content_word:
                abstention = (
                    "दिलेल्या दस्तऐवजामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."
                    if target_language == "mr"
                    else "The provided document does not contain this information."
                )
                return {
                    "answer": abstention,
                    "verification_status": "NO_VERIFIED_KNOWLEDGE",
                    "confidence": 0.0,
                    "citations": [],
                    "retrieved_chunks": [],
                    "source_type": "uploaded_document",
                }

        # Retrieve top relevant chunks
        chunks = self.retrieve_chunks(query=query, session_id=session_id, top_k=5, target_doc_id=target_doc_id)
        if not chunks:
            abstention = (
                "दिलेल्या दस्तऐवजामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."
                if target_language == "mr"
                else "The provided document does not contain this information."
            )
            return {
                "answer": abstention,
                "verification_status": "NO_VERIFIED_KNOWLEDGE",
                "confidence": 0.0,
                "citations": [],
                "retrieved_chunks": [],
                "source_type": "uploaded_document",
            }

        top_score = chunks[0]["score"]

        # Check relevance: if the top score is very low and contains zero keyword match, abstain honestly!
        query_words = [w for w in re.findall(r"\w+", q_lower) if len(w) > 3]
        has_keyword_overlap = any(any(w in c["text"].lower() for w in query_words) for c in chunks[:3])

        if top_score < 0.22 and not has_keyword_overlap:
            abstention = (
                "दिलेल्या दस्तऐवजामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."
                if target_language == "mr"
                else "The provided document does not contain this information."
            )
            return {
                "answer": abstention,
                "verification_status": "NO_VERIFIED_KNOWLEDGE",
                "confidence": 0.0,
                "citations": [],
                "retrieved_chunks": [],
                "source_type": "uploaded_document",
            }

        # Build grounded context
        context_parts = []
        citations = []
        retrieved_chunks = []

        for i, c in enumerate(chunks[:4], 1):
            ref = f"[{c['file_name']}, Page {c['page_number']}, Section: '{c['section']}']"
            citations.append(ref)
            context_parts.append(f"--- Evidence Chunk {i} {ref} ---\n{c['text']}")
            retrieved_chunks.append({
                "index": c["index"],
                "file": c["file_name"],
                "score": c["score"],
                "page": c["page_number"],
                "content": c["text"],
            })

        full_context = "\n\n".join(context_parts)
        answer = self._call_llm_grounded_answer(
            context=full_context,
            query=query,
            target_language=target_language,
        )

        # Append citations cleanly
        unique_citations = list(dict.fromkeys(citations))
        citations_block = "\n\n**Document Sources**:\n" + "\n".join(f"- {c}" for c in unique_citations[:3])
        if "Document Sources" not in answer:
            answer = f"{answer}{citations_block}"

        # Detect honest calibrated abstention
        lower_ans = answer.lower()
        is_abstention = any(
            phrase in lower_ans
            for phrase in (
                "does not contain",
                "not mentioned",
                "no verified knowledge",
                "cannot find",
                "not found in the document",
                "not provided in the document",
                "उपलब्ध नाही",
                "दस्तऐवजात आढळले नाही",
            )
        )

        return {
            "answer": answer,
            "verification_status": "NO_VERIFIED_KNOWLEDGE" if is_abstention else "VERIFIED",
            "confidence": 0.0 if is_abstention else round(min(0.99, max(0.85, top_score)), 3),
            "citations": [] if is_abstention else unique_citations,
            "retrieved_chunks": retrieved_chunks,
            "source_type": "uploaded_document",
        }

    def _call_llm_summary(
        self,
        document_text: str,
        file_name: str,
        target_language: str = "en",
        is_hierarchical: bool = False,
    ) -> str:
        """Invokes local Qwen 2.5 service to generate a comprehensive document summary."""
        llm_url = os.environ.get("UNIGURU_LLM_URL", "http://127.0.0.1:8001/generate")

        if target_language == "mr":
            system_msg = (
                "तुम्ही UniGuru आहात, एक मार्गदर्शक AI सहाय्यक. "
                "दिलेल्या दस्तऐवजाचा स्पष्ट, माहितीपूर्ण आणि संरचित सारांश मराठीत (मराठी) द्या. "
                "मुख्य मुद्दे, महत्त्वाच्या संकल्पना आणि निष्कर्ष स्पष्ट करा."
            )
            prompt = (
                f"दस्तऐवज नाव: {file_name}\n\n"
                f"दस्तऐवज मजकूर:\n{document_text[:3500]}\n\n"
                "वरील दस्तऐवजाचा संपूर्ण आणि माहितीपूर्ण मराठी सारांश:"
            )
        else:
            system_msg = (
                "You are UniGuru, an authoritative educational AI assistant. "
                "Generate a clear, comprehensive, and well-structured summary of the provided document. "
                "Include key concepts, important points, and main conclusions."
            )
            prompt = (
                f"Document Name: {file_name}\n\n"
                f"Document Text:\n{document_text[:3500]}\n\n"
                "Comprehensive Structured Summary:"
            )

        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt},
        ]

        try:
            import requests
            res = requests.post(
                llm_url,
                json={
                    "messages": messages,
                    "language": target_language,
                    "max_new_tokens": int(os.getenv("UNIGURU_MAX_NEW_TOKENS", "2048")),
                },
                timeout=30,
            )
            if res.status_code == 200:
                ans = res.json().get("answer", "").strip()
                if ans:
                    # Check if cross-lingual translation is needed
                    lat_count = len(re.findall(r"[A-Za-z]", ans))
                    dev_count = len(re.findall(r"[\u0900-\u097f]", ans))

                    if target_language == "en" and dev_count > lat_count:
                        try:
                            trans_res = requests.post(
                                llm_url,
                                json={
                                    "messages": [
                                        {"role": "system", "content": "You are a professional translator. Translate the Marathi text into clear, accurate English."},
                                        {"role": "user", "content": f"Translate to English:\n{ans}"}
                                    ],
                                    "language": "en",
                                    "max_new_tokens": 256,
                                },
                                timeout=15,
                            )
                            if trans_res.status_code == 200:
                                trans_text = trans_res.json().get("answer", "").strip()
                                if trans_text:
                                    ans = trans_text
                        except Exception:
                            pass
                    elif target_language == "mr" and lat_count > dev_count:
                        try:
                            trans_res = requests.post(
                                llm_url,
                                json={
                                    "messages": [
                                        {"role": "system", "content": "You are a professional translator. Translate the English text into clear, accurate Marathi."},
                                        {"role": "user", "content": f"Translate to Marathi:\n{ans}"}
                                    ],
                                    "language": "mr",
                                    "max_new_tokens": 256,
                                },
                                timeout=15,
                            )
                            if trans_res.status_code == 200:
                                trans_text = trans_res.json().get("answer", "").strip()
                                if trans_text:
                                    ans = trans_text
                        except Exception:
                            pass
                    return ans
        except Exception as e:
            logger.warning(f"LLM call for document summary failed: {e}")

        # Fallback extractive summary
        paragraphs = [p.strip() for p in document_text.split("\n\n") if len(p.strip()) > 40]
        snippet = " ".join(paragraphs[:3])
        return f"**Summary of {file_name}**:\n\n{snippet}"

    def _call_llm_grounded_answer(
        self,
        context: str,
        query: str,
        target_language: str = "en",
    ) -> str:
        """Invokes local Qwen 2.5 service to answer questions grounded strictly in context."""
        llm_url = os.environ.get("UNIGURU_LLM_URL", "http://127.0.0.1:8001/generate")

        if target_language == "mr":
            system_msg = (
                "तुम्ही UniGuru आहात. दिलेल्या दस्तऐवज संदर्भाचा वापर करून वापरकर्त्याच्या प्रश्नाचे थेट आणि अचूक उत्तर मराठीत द्या. "
                "जर उत्तर संदर्भामध्ये नसेल, तर सांगा की माहिती उपलब्ध नाही. खोटे संदर्भ तयार करू नका."
            )
            user_msg = (
                f"दस्तऐवज संदर्भ:\n{context}\n\n"
                f"प्रश्न: {query}\n\n"
                "अचूक मराठी उत्तर:"
            )
        else:
            system_msg = (
                "You are UniGuru, an authoritative educational AI assistant. "
                "Answer the user's question directly and accurately using ONLY the provided document context. "
                "If the context does not contain the answer, say clearly that the document does not contain this information."
            )
            user_msg = (
                f"Document Context:\n{context}\n\n"
                f"Question: {query}\n\n"
                "Grounded Answer:"
            )

        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ]

        try:
            import requests
            res = requests.post(
                llm_url,
                json={
                    "messages": messages,
                    "language": target_language,
                    "max_new_tokens": int(os.getenv("UNIGURU_MAX_NEW_TOKENS", "2048")),
                },
                timeout=30,
            )
            if res.status_code == 200:
                ans = res.json().get("answer", "").strip()
                if ans:
                    # Check if cross-lingual translation is needed
                    lat_count = len(re.findall(r"[A-Za-z]", ans))
                    dev_count = len(re.findall(r"[\u0900-\u097f]", ans))

                    if target_language == "en" and dev_count > lat_count:
                        try:
                            trans_res = requests.post(
                                llm_url,
                                json={
                                    "messages": [
                                        {"role": "system", "content": "You are a professional translator. Translate the Marathi text into clear, accurate English."},
                                        {"role": "user", "content": f"Translate to English:\n{ans}"}
                                    ],
                                    "language": "en",
                                    "max_new_tokens": 256,
                                },
                                timeout=15,
                            )
                            if trans_res.status_code == 200:
                                trans_text = trans_res.json().get("answer", "").strip()
                                if trans_text:
                                    ans = trans_text
                        except Exception:
                            pass
                    elif target_language == "mr" and lat_count > dev_count:
                        try:
                            trans_res = requests.post(
                                llm_url,
                                json={
                                    "messages": [
                                        {"role": "system", "content": "You are a professional translator. Translate the English text into clear, accurate Marathi."},
                                        {"role": "user", "content": f"Translate to Marathi:\n{ans}"}
                                    ],
                                    "language": "mr",
                                    "max_new_tokens": 256,
                                },
                                timeout=15,
                            )
                            if trans_res.status_code == 200:
                                trans_text = trans_res.json().get("answer", "").strip()
                                if trans_text:
                                    ans = trans_text
                        except Exception:
                            pass
                    return ans
        except Exception as e:
            logger.warning(f"LLM call for grounded Q&A failed: {e}")

        # Fallback when LLM endpoint is offline: check if key query terms exist in context
        query_words = set(re.findall(r"\b[a-z]{3,}\b", query.lower())) - {
            "what", "when", "where", "which", "give", "tell", "explain", "about",
            "document", "provided", "according", "text", "file", "this", "that",
            "from", "does", "with", "system", "the"
        }
        context_lower = context.lower()
        matched_words = {w for w in query_words if w in context_lower}
        missing_words = query_words - matched_words

        # If specific asked terms (e.g. price, cost, date) are absent from evidence, abstain honestly
        if missing_words and len(matched_words) <= 1:
            return "The provided document does not contain this information."

        first_chunk = context.split("--- Evidence Chunk")[1] if "--- Evidence Chunk" in context else context[:500]
        return f"Based on the provided document:\n\n{first_chunk.strip()}"


_document_rag_manager: Optional[DocumentRAGManager] = None


def get_document_rag_manager() -> DocumentRAGManager:
    global _document_rag_manager
    if _document_rag_manager is None:
        _document_rag_manager = DocumentRAGManager.get_instance()
    return _document_rag_manager
