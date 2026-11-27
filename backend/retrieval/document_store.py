"""Durable, owner-scoped persistence for document metadata and session ownership (MongoDB with SQLite fallback)."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional

from pymongo.database import Database
from pymongo.errors import PyMongoError

from backend.service.mongodb import get_mongo_database

logger = logging.getLogger("uniguru.retrieval.document_store")


class ProcessingStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    INDEXED = "INDEXED"
    FAILED = "FAILED"


def default_document_db_path() -> Path:
    configured = os.getenv("UNIGURU_DOC_DB_PATH", "").strip()
    if configured:
        return Path(configured)
    if os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production":
        return Path("/var/lib/uniguru/documents.sqlite3")
    return Path(__file__).resolve().parents[2] / "logs" / "documents.sqlite3"


class DocumentMetadataStore:
    """
    Persistent store for document_sessions and document_records.
    Uses MongoDB when configured (or injected), falling back to local SQLite.
    """

    def __init__(
        self,
        database: Database | None = None,
        sqlite_path: str | Path | None = None,
    ) -> None:
        self._database = database
        self._sqlite_path = Path(sqlite_path) if sqlite_path is not None else default_document_db_path()
        self._use_mongo = False
        self._ready = False
        self._init_lock = Lock()

    def _ensure_ready(self) -> Database | None:
        if self._ready:
            return self._database

        with self._init_lock:
            if self._ready:
                return self._database

            uri = os.getenv("MONGODB_URI", "").strip()
            if self._database is not None or uri:
                try:
                    db = self._database if self._database is not None else get_mongo_database()
                    db["document_sessions"].create_index("owner_id")
                    db["document_records"].create_index("session_id")
                    db["document_records"].create_index("user_id")
                    self._database = db
                    self._use_mongo = True
                    self._ready = True
                    logger.info("DocumentMetadataStore initialized with MongoDB backend")
                    return self._database
                except Exception as exc:
                    logger.warning("MongoDB unavailable (%s); DocumentMetadataStore falling back to SQLite", exc)

            self._init_sqlite()
            self._use_mongo = False
            self._ready = True
            logger.info("DocumentMetadataStore initialized with SQLite backend at %s", self._sqlite_path)
            return None

    def _connect_sqlite(self) -> sqlite3.Connection:
        self._sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._sqlite_path, timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with closing(self._connect_sqlite()) as conn:
            with conn:
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS document_sessions (
                        session_id TEXT PRIMARY KEY,
                        owner_id TEXT NOT NULL,
                        document_ids TEXT NOT NULL,
                        expires_at TEXT,
                        updated_at TEXT NOT NULL
                    )"""
                )
                conn.execute("CREATE INDEX IF NOT EXISTS idx_doc_sessions_owner ON document_sessions(owner_id)")
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS document_records (
                        document_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        session_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )"""
                )
                conn.execute("CREATE INDEX IF NOT EXISTS idx_doc_records_session ON document_records(session_id)")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_doc_records_user ON document_records(user_id)")

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def is_session_expired(session_data: Optional[Dict[str, Any]]) -> bool:
        if not session_data:
            return False
        expires_at = session_data.get("expires_at")
        if not expires_at:
            return False
        try:
            exp_dt = datetime.fromisoformat(str(expires_at))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) >= exp_dt
        except ValueError:
            return False

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        self._ensure_ready()
        if self._use_mongo and self._database is not None:
            try:
                doc = self._database["document_sessions"].find_one({"_id": session_id})
            except PyMongoError as exc:
                raise RuntimeError(f"MongoDB error reading session '{session_id}': {exc}") from exc
            if not doc:
                return None
            return {
                "session_id": str(doc["_id"]),
                "owner_id": str(doc["owner_id"]),
                "document_ids": list(doc.get("document_ids") or []),
                "expires_at": doc.get("expires_at"),
                "updated_at": doc.get("updated_at"),
            }

        with closing(self._connect_sqlite()) as conn:
            row = conn.execute(
                "SELECT session_id, owner_id, document_ids, expires_at, updated_at FROM document_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            return {
                "session_id": str(row["session_id"]),
                "owner_id": str(row["owner_id"]),
                "document_ids": list(json.loads(row["document_ids"])),
                "expires_at": row["expires_at"],
                "updated_at": row["updated_at"],
            }

    def upsert_session(
        self,
        session_id: str,
        owner_id: str,
        document_ids: List[str],
        expires_at: Optional[str] = None,
    ) -> None:
        self._ensure_ready()
        now_iso = self._now_iso()
        dedup_ids = list(dict.fromkeys(document_ids))
        if self._use_mongo and self._database is not None:
            try:
                self._database["document_sessions"].replace_one(
                    {"_id": session_id},
                    {
                        "_id": session_id,
                        "owner_id": owner_id,
                        "document_ids": dedup_ids,
                        "expires_at": expires_at,
                        "updated_at": now_iso,
                    },
                    upsert=True,
                )
                return
            except PyMongoError as exc:
                raise RuntimeError(f"MongoDB error persisting session '{session_id}': {exc}") from exc

        with closing(self._connect_sqlite()) as conn:
            with conn:
                conn.execute(
                    """INSERT INTO document_sessions (session_id, owner_id, document_ids, expires_at, updated_at)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(session_id) DO UPDATE SET
                         owner_id = excluded.owner_id,
                         document_ids = excluded.document_ids,
                         expires_at = COALESCE(excluded.expires_at, document_sessions.expires_at),
                         updated_at = excluded.updated_at""",
                    (session_id, owner_id, json.dumps(dedup_ids), expires_at, now_iso),
                )

    def set_session_expiry(self, session_id: str, expires_at: Optional[str]) -> None:
        existing = self.get_session(session_id)
        if not existing:
            return
        self.upsert_session(
            session_id=session_id,
            owner_id=existing["owner_id"],
            document_ids=existing["document_ids"],
            expires_at=expires_at,
        )

    def append_session_document(
        self,
        session_id: str,
        owner_id: str,
        document_id: str,
        expires_at: Optional[str] = None,
    ) -> None:
        existing = self.get_session(session_id)
        if existing is not None:
            if existing["owner_id"] != owner_id:
                raise PermissionError(
                    f"User '{owner_id}' is not authorized to modify session '{session_id}' owned by '{existing['owner_id']}'."
                )
            doc_ids = list(existing["document_ids"])
            if document_id not in doc_ids:
                doc_ids.append(document_id)
            effective_expiry = expires_at if expires_at is not None else existing.get("expires_at")
        else:
            doc_ids = [document_id]
            effective_expiry = expires_at
        self.upsert_session(session_id, owner_id, doc_ids, expires_at=effective_expiry)

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        self._ensure_ready()
        if self._use_mongo and self._database is not None:
            try:
                doc = self._database["document_records"].find_one({"_id": document_id})
            except PyMongoError as exc:
                raise RuntimeError(f"MongoDB error reading document '{document_id}': {exc}") from exc
            if not doc:
                return None
            payload = dict(doc.get("payload") or {})
            payload["document_id"] = str(doc["_id"])
            payload["user_id"] = str(doc.get("user_id") or payload.get("user_id", ""))
            payload["session_id"] = str(doc.get("session_id") or payload.get("session_id", ""))
            payload["status"] = str(doc.get("status") or payload.get("status", ProcessingStatus.INDEXED.value))
            return payload

        with closing(self._connect_sqlite()) as conn:
            row = conn.execute(
                "SELECT document_id, user_id, session_id, status, payload FROM document_records WHERE document_id = ?",
                (document_id,),
            ).fetchone()
            if row is None:
                return None
            payload = dict(json.loads(row["payload"]))
            payload["document_id"] = str(row["document_id"])
            payload["user_id"] = str(row["user_id"])
            payload["session_id"] = str(row["session_id"])
            payload["status"] = str(row["status"])
            return payload

    def get_session_documents(self, session_id: str) -> List[Dict[str, Any]]:
        sess = self.get_session(session_id)
        if not sess:
            return []
        docs: List[Dict[str, Any]] = []
        for doc_id in sess["document_ids"]:
            rec = self.get_document(doc_id)
            if rec is not None:
                docs.append(rec)
        return docs

    def upsert_document(self, doc_payload: Dict[str, Any]) -> None:
        self._ensure_ready()
        doc_id = str(doc_payload["document_id"])
        user_id = str(doc_payload["user_id"])
        session_id = str(doc_payload["session_id"])
        status = str(doc_payload.get("status") or ProcessingStatus.PENDING.value)
        now_iso = self._now_iso()
        stored_payload = dict(doc_payload)
        stored_payload["updated_at"] = now_iso

        if self._use_mongo and self._database is not None:
            try:
                self._database["document_records"].replace_one(
                    {"_id": doc_id},
                    {
                        "_id": doc_id,
                        "user_id": user_id,
                        "session_id": session_id,
                        "status": status,
                        "payload": stored_payload,
                        "updated_at": now_iso,
                    },
                    upsert=True,
                )
                return
            except PyMongoError as exc:
                raise RuntimeError(f"MongoDB error persisting document '{doc_id}': {exc}") from exc

        with closing(self._connect_sqlite()) as conn:
            with conn:
                conn.execute(
                    """INSERT INTO document_records (document_id, user_id, session_id, status, payload, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(document_id) DO UPDATE SET
                         user_id = excluded.user_id,
                         session_id = excluded.session_id,
                         status = excluded.status,
                         payload = excluded.payload,
                         updated_at = excluded.updated_at""",
                    (doc_id, user_id, session_id, status, json.dumps(stored_payload), now_iso),
                )

    def update_document_status(self, document_id: str, status: ProcessingStatus | str, error: Optional[str] = None) -> None:
        existing = self.get_document(document_id)
        if existing is None:
            return
        existing["status"] = status.value if isinstance(status, ProcessingStatus) else str(status)
        if error is not None:
            existing["error"] = error
        self.upsert_document(existing)
