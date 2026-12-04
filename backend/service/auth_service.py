"""
MongoDB-backed authentication service for UniGuru with automatic SQLite fallback.
Handles email/password signup & login, Google OAuth tokens, and token session verification.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Dict, Optional

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from service.mongodb import get_mongo_database, migration_marker, record_migration

logger = logging.getLogger("uniguru.service.auth_service")


class AuthServiceUnavailableError(RuntimeError):
    """Raised when the configured primary authentication database is temporarily unavailable."""

    is_service_unavailable = True

_COMMON_WEAK_PASSWORDS = {
    "1234567890", "password123", "password1234", "qwerty12345", "1111111111",
    "admin12345", "letmein1234", "welcome1234", "iloveyou123", "abc1234567",
}


def _min_password_length() -> int:
    try:
        return max(8, int(os.getenv("UNIGURU_MIN_PASSWORD_LENGTH", "10")))
    except ValueError:
        return 10


def _session_ttl_seconds() -> int:
    try:
        return max(300, int(os.getenv("UNIGURU_SESSION_TTL_SECONDS", str(24 * 3600))))
    except ValueError:
        return 24 * 3600


def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def _validate_password_policy(password: str) -> None:
    min_len = _min_password_length()
    if not isinstance(password, str) or len(password) < min_len:
        raise ValueError(f"Password must be at least {min_len} characters")
    if password.strip().lower() in _COMMON_WEAK_PASSWORDS or len(set(password)) < 3:
        raise ValueError("Password is too common or weak. Please choose a stronger password.")


def default_legacy_user_db_path() -> Path:
    configured = os.getenv("UNIGURU_USER_DB_PATH", "").strip()
    if configured:
        return Path(configured)
    if os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production":
        return Path("/var/lib/uniguru/users.sqlite3")
    return Path(__file__).resolve().parents[2] / "logs" / "users.sqlite3"


class LocalAuthService:
    """Authentication service with MongoDB storage and automatic local SQLite fallback."""

    def __init__(
        self,
        database: Database | None = None,
        legacy_db_path: str | Path | None = None,
    ) -> None:
        self.enabled = True
        self._database = database
        self._legacy_db_path = (
            Path(legacy_db_path)
            if legacy_db_path is not None
            else default_legacy_user_db_path()
        )
        self._use_mongo = False
        self._ready = False
        self._mongo_degraded = False
        self._last_mongo_retry_at: float = 0.0
        self._initialization_lock = Lock()

    def _ensure_ready(self) -> Database | None:
        uri = os.getenv("MONGODB_URI", "").strip()
        if self._ready:
            if self._use_mongo or self._database is not None or not uri:
                return self._database
            if (time.monotonic() - self._last_mongo_retry_at) < 30.0:
                return None

        with self._initialization_lock:
            if self._ready:
                if self._use_mongo or self._database is not None or not uri:
                    return self._database
                if (time.monotonic() - self._last_mongo_retry_at) < 30.0:
                    return None

            if self._database is not None or uri:
                try:
                    database = (
                        self._database if self._database is not None else get_mongo_database()
                    )
                    database["users"].create_index("email", unique=True)
                    database["sessions"].create_index("user_id")

                    if self._legacy_db_path is not None and self._legacy_db_path.is_file():
                        self._migrate_legacy_data(database, self._legacy_db_path)

                    self._database = database
                    self._use_mongo = True
                    self._mongo_degraded = False
                    self._ready = True
                    logger.info("LocalAuthService initialized with MongoDB backend")
                    return self._database
                except Exception as exc:
                    self._mongo_degraded = bool(uri)
                    self._last_mongo_retry_at = time.monotonic()
                    logger.warning("MongoDB unavailable (%s); LocalAuthService falling back to SQLite", exc)

            self._init_sqlite()
            self._use_mongo = False
            self._mongo_degraded = bool(uri)
            self._ready = True
            logger.info("LocalAuthService initialized with SQLite backend at %s", self._legacy_db_path)
            return None

    def _init_sqlite(self) -> None:
        path = self._legacy_db_path or default_legacy_user_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect_sqlite() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password_hash TEXT,
                    created_at TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )"""
            )

    def _connect_sqlite(self) -> sqlite3.Connection:
        path = self._legacy_db_path or default_legacy_user_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _migration_id(path: Path) -> str:
        path_hash = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()
        return f"sqlite-users-v1:{path_hash}"

    @classmethod
    def _migrate_legacy_data(cls, database: Database, path: Path) -> None:
        marker = cls._migration_id(path)
        if migration_marker(database, marker) or not path.is_file():
            return

        with sqlite3.connect(path) as connection:
            connection.row_factory = sqlite3.Row
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if "users" in tables:
                for row in connection.execute(
                    "SELECT id, email, name, password_hash, created_at, is_active FROM users"
                ):
                    user = {
                        "_id": str(row["id"]),
                        "email": row["email"],
                        "name": row["name"],
                        "password_hash": row["password_hash"],
                        "created_at": row["created_at"],
                        "is_active": bool(row["is_active"]),
                    }
                    if database["users"].find_one({"email": user["email"]}) is None:
                        database["users"].replace_one(
                            {"_id": user["_id"]}, user, upsert=True
                        )

            if "sessions" in tables:
                for row in connection.execute(
                    "SELECT token, user_id, created_at, expires_at FROM sessions"
                ):
                    session = {
                        "_id": row["token"],
                        "user_id": str(row["user_id"]),
                        "created_at": row["created_at"],
                        "expires_at": row["expires_at"],
                    }
                    database["sessions"].replace_one(
                        {"_id": session["_id"]}, session, upsert=True
                    )

        record_migration(database, marker)
        logger.info("Imported legacy SQLite authentication data from %s", path)

    def _mirror_user_to_sqlite(
        self,
        user_id: str,
        email: str,
        name: str,
        password_hash: Optional[str],
        created_at: str,
        is_active: bool = True,
    ) -> None:
        """Best-effort mirror of user account into local SQLite so fallback logins never lose users."""
        if self._legacy_db_path is None:
            return
        try:
            self._init_sqlite()
            with self._connect_sqlite() as conn:
                conn.execute(
                    """INSERT INTO users (id, email, name, password_hash, created_at, is_active)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(email) DO UPDATE SET
                         name = excluded.name,
                         password_hash = COALESCE(excluded.password_hash, users.password_hash),
                         is_active = excluded.is_active""",
                    (user_id, email, name, password_hash, created_at, 1 if is_active else 0),
                )
                conn.commit()
        except Exception as exc:
            logger.debug("Non-fatal SQLite user mirror skipped: %s", type(exc).__name__)

    def _lookup_sqlite_user_and_sync_to_mongo(
        self, norm_email: str, password: str
    ) -> Optional[Dict[str, Any]]:
        """If a user registered during SQLite fallback, verify and promote to MongoDB on login."""
        if self._legacy_db_path is None or not self._legacy_db_path.is_file() or self._database is None:
            return None
        try:
            with self._connect_sqlite() as conn:
                row = conn.execute(
                    "SELECT id, email, name, password_hash, created_at, is_active FROM users WHERE email = ?",
                    (norm_email,),
                ).fetchone()
        except Exception:
            return None
        if not row or not row["is_active"]:
            return None
        if not self._verify_password(password, row["password_hash"] or ""):
            return None

        user_doc = {
            "_id": str(row["id"]),
            "email": str(row["email"]),
            "name": str(row["name"]),
            "password_hash": row["password_hash"],
            "created_at": row["created_at"],
            "is_active": True,
        }
        try:
            self._database["users"].insert_one(user_doc)
        except DuplicateKeyError:
            existing = self._database["users"].find_one({"email": norm_email})
            if existing is not None:
                return existing
        return user_doc

    @staticmethod
    def _hash_password(password: str) -> str:
        """Hash a password using PBKDF2-HMAC-SHA256 (NIST compliant, zero external deps)."""
        salt = secrets.token_bytes(16)
        key = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations=100_000,
            dklen=32,
        )
        salt_b64 = base64.b64encode(salt).decode("ascii")
        key_b64 = base64.b64encode(key).decode("ascii")
        return f"pbkdf2_sha256$100000${salt_b64}${key_b64}"

    @staticmethod
    def _verify_password(password: str, hashed: str) -> bool:
        """Verify a password against a PBKDF2-HMAC-SHA256 hash or legacy argon2/bcrypt string."""
        if not hashed:
            return False

        if hashed.startswith("pbkdf2_sha256$"):
            try:
                parts = hashed.split("$")
                if len(parts) != 4:
                    return False
                _, iter_str, salt_b64, key_b64 = parts
                iterations = int(iter_str)
                salt = base64.b64decode(salt_b64.encode("ascii"))
                expected_key = base64.b64decode(key_b64.encode("ascii"))
                actual_key = hashlib.pbkdf2_hmac(
                    "sha256",
                    password.encode("utf-8"),
                    salt,
                    iterations=iterations,
                    dklen=len(expected_key),
                )
                return hmac.compare_digest(actual_key, expected_key)
            except Exception as exc:
                logger.error("Error verifying PBKDF2 password: %s", exc)
                return False

        try:
            from passlib.hash import pbkdf2_sha256
            if pbkdf2_sha256.identify(hashed):
                return bool(pbkdf2_sha256.verify(password, hashed))
        except Exception:
            pass

        try:
            import bcrypt
            return bool(bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8")))
        except Exception:
            pass

        return False

    def signup_with_email(self, email: str, password: str, name: str) -> Dict[str, Any]:
        """Sign up a new user with email and password."""
        norm_email = email.strip().lower()
        norm_name = name.strip() or norm_email.split("@")[0].title()

        if "@" not in norm_email or "." not in norm_email.split("@")[-1]:
            raise ValueError("Please enter a valid email address")
        _validate_password_policy(password)

        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        expires_iso = (now_dt + timedelta(seconds=_session_ttl_seconds())).isoformat()
        user_id = str(uuid.uuid4())
        token = secrets.token_hex(32)
        token_hash = _hash_session_token(token)
        pwd_hash = self._hash_password(password)

        self._ensure_ready()
        if self._mongo_degraded and not self._use_mongo:
            raise AuthServiceUnavailableError(
                "Primary authentication database is temporarily unavailable. Please try again."
            )
        if self._use_mongo and self._database is not None:
            user = {
                "_id": user_id,
                "email": norm_email,
                "name": norm_name,
                "password_hash": pwd_hash,
                "created_at": now_iso,
                "is_active": True,
            }
            session = {"_id": token_hash, "user_id": user_id, "created_at": now_iso, "expires_at": expires_iso}
            try:
                self._database["users"].insert_one(user)
            except DuplicateKeyError as exc:
                raise ValueError("This email is already registered. Please login instead.") from exc
            except PyMongoError as exc:
                raise AuthServiceUnavailableError(
                    "Primary authentication database is temporarily unavailable. Please try again."
                ) from exc

            try:
                self._database["sessions"].insert_one(session)
            except PyMongoError as exc:
                try:
                    self._database["users"].delete_one({"_id": user_id})
                except PyMongoError:
                    pass
                raise AuthServiceUnavailableError(
                    "Primary authentication database is temporarily unavailable. Please try again."
                ) from exc
            self._mirror_user_to_sqlite(user_id, norm_email, norm_name, pwd_hash, now_iso, is_active=True)
        else:
            with self._connect_sqlite() as conn:
                existing = conn.execute("SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
                if existing:
                    raise ValueError("This email is already registered. Please login instead.")
                conn.execute(
                    "INSERT INTO users (id, email, name, password_hash, created_at, is_active) VALUES (?, ?, ?, ?, ?, 1)",
                    (user_id, norm_email, norm_name, pwd_hash, now_iso),
                )
                conn.execute(
                    "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (token_hash, user_id, now_iso, expires_iso),
                )
                conn.commit()

        return {
            "success": True,
            "user": {"id": user_id, "email": norm_email, "name": norm_name},
            "token": token,
            "requires_email_verification": False,
            "message": "Account created successfully",
        }

    def login_with_email(self, email: str, password: str) -> Dict[str, Any]:
        """Login an existing user with email and password."""
        norm_email = email.strip().lower()
        if not norm_email or not password:
            raise ValueError("Email and password are required")

        self._ensure_ready()
        token = secrets.token_hex(32)
        token_hash = _hash_session_token(token)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        expires_iso = (now_dt + timedelta(seconds=_session_ttl_seconds())).isoformat()

        if self._use_mongo and self._database is not None:
            try:
                user = self._database["users"].find_one({"email": norm_email})
            except PyMongoError as exc:
                raise AuthServiceUnavailableError(
                    "Primary authentication database is temporarily unavailable. Please try again."
                ) from exc
            if user is None:
                user = self._lookup_sqlite_user_and_sync_to_mongo(norm_email, password)
            if not user or not user.get("is_active"):
                raise ValueError("Invalid email or password")
            if not self._verify_password(password, user.get("password_hash") or ""):
                raise ValueError("Invalid email or password")

            try:
                self._database["sessions"].insert_one(
                    {
                        "_id": token_hash,
                        "user_id": user["_id"],
                        "created_at": now_iso,
                        "expires_at": expires_iso,
                    }
                )
            except PyMongoError as exc:
                raise AuthServiceUnavailableError(
                    "Primary authentication database is temporarily unavailable. Please try again."
                ) from exc
            return {
                "success": True,
                "user": {
                    "id": user["_id"],
                    "email": norm_email,
                    "name": user.get("name") or norm_email.split("@")[0].title(),
                },
                "token": token,
            }
        else:
            with self._connect_sqlite() as conn:
                row = conn.execute(
                    "SELECT id, email, name, password_hash, is_active FROM users WHERE email = ?",
                    (norm_email,),
                ).fetchone()
                if not row:
                    if self._mongo_degraded:
                        raise AuthServiceUnavailableError(
                            "Primary authentication database is temporarily unavailable. Please try again."
                        )
                    raise ValueError("Invalid email or password")
                if not row["is_active"]:
                    raise ValueError("Invalid email or password")
                if not self._verify_password(password, row["password_hash"] or ""):
                    raise ValueError("Invalid email or password")

                conn.execute("DELETE FROM sessions WHERE expires_at IS NOT NULL AND expires_at <= ?", (now_iso,))
                conn.execute(
                    "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (token_hash, row["id"], now_iso, expires_iso),
                )
                conn.commit()
                return {
                    "success": True,
                    "user": {
                        "id": row["id"],
                        "email": norm_email,
                        "name": row["name"] or norm_email.split("@")[0].title(),
                    },
                    "token": token,
                }

    def verify_google_token(
        self,
        google_token: str,
        client_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Cryptographically verify a Google ID token and issue a local session token."""
        if not google_token or not isinstance(google_token, str) or not google_token.strip():
            raise ValueError("Google token is required")

        expected_audience = (
            client_id
            or os.getenv("GOOGLE_CLIENT_ID")
            or os.getenv("UNIGURU_GOOGLE_CLIENT_ID")
            or os.getenv("VITE_GOOGLE_CLIENT_ID")
            or ""
        ).strip()
        if not expected_audience:
            raise ValueError("Google OAuth client ID is not configured on the server")

        try:
            from google.auth.transport import requests as google_requests
            from google.oauth2 import id_token as google_id_token

            idinfo = google_id_token.verify_oauth2_token(
                google_token.strip(),
                google_requests.Request(),
                audience=expected_audience,
            )
        except Exception as exc:
            logger.warning("Google ID token cryptographic verification failed: %s", type(exc).__name__)
            raise ValueError("Invalid or expired Google ID token") from exc

        if not isinstance(idinfo, dict):
            raise ValueError("Invalid Google ID token payload")

        issuer = str(idinfo.get("iss") or "").strip()
        if issuer not in ("accounts.google.com", "https://accounts.google.com"):
            raise ValueError("Invalid Google ID token issuer")

        if idinfo.get("email_verified") is False:
            raise ValueError("Google account email is not verified")

        sub = str(idinfo.get("sub") or "").strip()
        email = str(idinfo.get("email") or "").strip().lower()
        if not sub or not email or "@" not in email:
            raise ValueError("Google ID token missing required identity claims")

        name = str(idinfo.get("name") or idinfo.get("given_name") or email.split("@")[0].title()).strip()

        self._ensure_ready()
        token = secrets.token_hex(32)
        token_hash = _hash_session_token(token)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        expires_iso = (now_dt + timedelta(seconds=_session_ttl_seconds())).isoformat()

        if self._use_mongo and self._database is not None:
            user = self._database["users"].find_one({"email": email})
            if user is None:
                user_id = f"google_{sub}"
                candidate = {
                    "_id": user_id,
                    "email": email,
                    "name": name,
                    "password_hash": None,
                    "created_at": now_iso,
                    "is_active": True,
                }
                try:
                    self._database["users"].insert_one(candidate)
                    user = candidate
                except DuplicateKeyError:
                    user = self._database["users"].find_one({"email": email})
                    if user is None:
                        raise
            else:
                user_id = user["_id"]
                name = user.get("name") or name

            self._database["sessions"].insert_one(
                {
                    "_id": token_hash,
                    "user_id": user_id,
                    "created_at": now_iso,
                    "expires_at": expires_iso,
                }
            )
            return {
                "success": True,
                "user": {
                    "id": user_id,
                    "email": email,
                    "name": user.get("name") or name,
                },
                "token": token,
            }
        else:
            with self._connect_sqlite() as conn:
                row = conn.execute("SELECT id, email, name FROM users WHERE email = ?", (email,)).fetchone()
                if row:
                    user_id = row["id"]
                    user_name = row["name"] or name
                else:
                    user_id = f"google_{sub}"
                    user_name = name
                    conn.execute(
                        "INSERT INTO users (id, email, name, password_hash, created_at, is_active) VALUES (?, ?, ?, NULL, ?, 1)",
                        (user_id, email, user_name, now_iso),
                    )
                conn.execute(
                    "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (token_hash, user_id, now_iso, expires_iso),
                )
                conn.commit()
                return {
                    "success": True,
                    "user": {
                        "id": user_id,
                        "email": email,
                        "name": user_name,
                    },
                    "token": token,
                }

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify an authentication bearer token (hashed + expiration enforced) and return user identity."""
        if not token or not token.strip():
            return None

        self._ensure_ready()
        clean_token = token.strip()
        token_hash = _hash_session_token(clean_token)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()

        if self._use_mongo and self._database is not None:
            session = self._database["sessions"].find_one({"_id": token_hash})
            if session is None:
                # Safe legacy migration if an existing plaintext token exists
                legacy = self._database["sessions"].find_one({"_id": clean_token})
                if legacy is not None:
                    new_exp = legacy.get("expires_at") or (now_dt + timedelta(seconds=_session_ttl_seconds())).isoformat()
                    self._database["sessions"].replace_one(
                        {"_id": token_hash},
                        {"_id": token_hash, "user_id": legacy["user_id"], "created_at": legacy.get("created_at", now_iso), "expires_at": new_exp},
                        upsert=True,
                    )
                    self._database["sessions"].delete_one({"_id": clean_token})
                    session = self._database["sessions"].find_one({"_id": token_hash})
            if session is None:
                return None
            exp_raw = session.get("expires_at")
            if exp_raw:
                try:
                    exp_dt = exp_raw if isinstance(exp_raw, datetime) else datetime.fromisoformat(str(exp_raw))
                    if exp_dt.tzinfo is None:
                        exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                    if exp_dt <= now_dt:
                        self._database["sessions"].delete_one({"_id": token_hash})
                        return None
                except ValueError:
                    pass
            user = self._database["users"].find_one(
                {"_id": session["user_id"], "is_active": True}
            )
            if user is None:
                return None
            return {"id": user["_id"], "email": user["email"], "name": user["name"]}
        else:
            try:
                with self._connect_sqlite() as conn:
                    row = conn.execute(
                        """SELECT s.token AS s_token, s.expires_at, u.id, u.email, u.name, u.is_active
                           FROM sessions s
                           JOIN users u ON s.user_id = u.id
                           WHERE s.token = ? OR s.token = ?""",
                        (token_hash, clean_token),
                    ).fetchone()
                    if not row or not row["is_active"]:
                        return None
                    if row["expires_at"]:
                        exp_dt = datetime.fromisoformat(row["expires_at"])
                        if exp_dt.tzinfo is None:
                            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                        if exp_dt <= now_dt:
                            conn.execute("DELETE FROM sessions WHERE token = ?", (row["s_token"],))
                            conn.commit()
                            return None
                    if row["s_token"] == clean_token and clean_token != token_hash:
                        # Migrate legacy plaintext session row to hashed + expiring
                        new_exp = row["expires_at"] or (now_dt + timedelta(seconds=_session_ttl_seconds())).isoformat()
                        conn.execute(
                            "UPDATE sessions SET token = ?, expires_at = ? WHERE token = ?",
                            (token_hash, new_exp, clean_token),
                        )
                        conn.commit()
                    return {"id": row["id"], "email": row["email"], "name": row["name"]}
            except Exception as exc:
                logger.warning("Session token verification failed: %s", type(exc).__name__)
            return None
    
    def create_password_reset_token(self, email: str) -> Optional[str]:
        """Create a hashed, single-use password reset token."""
        norm_email = email.strip().lower()
        if not norm_email:
            return None

        self._ensure_ready()

        now = datetime.now(timezone.utc)
        expires_at = now.timestamp() + 30 * 60
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        if self._use_mongo and self._database is not None:
            user = self._database["users"].find_one(
                {"email": norm_email, "is_active": True},
                {"_id": 1},
            )
            if not user:
                return None

            self._database["password_reset_tokens"].insert_one({
                "_id": token_hash,
                "user_id": user["_id"],
                "created_at": now,
                "expires_at": datetime.fromtimestamp(expires_at, timezone.utc),
            })
        else:
            expiry = datetime.fromtimestamp(
                expires_at, timezone.utc
            ).isoformat()

            with self._connect_sqlite() as conn:
                user = conn.execute(
                    "SELECT id FROM users WHERE email = ? AND is_active = 1",
                    (norm_email,),
                ).fetchone()

                if not user:
                    return None

                conn.execute(
                    """INSERT INTO password_reset_tokens
                       (token_hash, user_id, expires_at, created_at)
                       VALUES (?, ?, ?, ?)""",
                    (token_hash, user["id"], expiry, now.isoformat()),
                )
                conn.commit()

        return token

    def reset_password(self, token: str, new_password: str) -> bool:
        """Consume a valid reset token and update the user's password."""
        if not token:
            raise ValueError("Invalid token or password")
        _validate_password_policy(new_password)

        self._ensure_ready()

        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        password_hash = self._hash_password(new_password)

        if self._use_mongo and self._database is not None:
            # Atomically consume the token so it cannot be reused.
            reset_record = self._database["password_reset_tokens"].find_one_and_delete({
                "_id": token_hash,
                "expires_at": {"$gt": now},
            })

            if not reset_record:
                return False

            result = self._database["users"].update_one(
                {"_id": reset_record["user_id"], "is_active": True},
                {"$set": {"password_hash": password_hash}},
            )

            if result.modified_count != 1:
                return False

            # Invalidate existing sessions after a password change.
            self._database["sessions"].delete_many(
                {"user_id": reset_record["user_id"]}
            )
            updated_user = self._database["users"].find_one({"_id": reset_record["user_id"]})
            if updated_user:
                self._mirror_user_to_sqlite(
                    user_id=str(updated_user["_id"]),
                    email=str(updated_user["email"]),
                    name=str(updated_user.get("name") or ""),
                    password_hash=password_hash,
                    created_at=str(updated_user.get("created_at") or now.isoformat()),
                    is_active=bool(updated_user.get("is_active", True)),
                )
            return True

        with self._connect_sqlite() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")

                reset_record = conn.execute(
                    """SELECT user_id, expires_at
                       FROM password_reset_tokens
                       WHERE token_hash = ?""",
                    (token_hash,),
                ).fetchone()

                if not reset_record:
                    conn.rollback()
                    return False

                expiry = datetime.fromisoformat(reset_record["expires_at"])
                if expiry <= now:
                    conn.execute(
                        "DELETE FROM password_reset_tokens WHERE token_hash = ?",
                        (token_hash,),
                    )
                    conn.commit()
                    return False

                user_update = conn.execute(
                    """UPDATE users SET password_hash = ?
                       WHERE id = ? AND is_active = 1""",
                    (password_hash, reset_record["user_id"]),
                )

                if user_update.rowcount != 1:
                    conn.rollback()
                    return False

                conn.execute(
                    "DELETE FROM password_reset_tokens WHERE token_hash = ?",
                    (token_hash,),
                )
                conn.execute(
                    "DELETE FROM sessions WHERE user_id = ?",
                    (reset_record["user_id"],),
                )
                conn.commit()
                return True

            except Exception:
                conn.rollback()
                raise

    def logout(self, token: str) -> bool:
        """Invalidate a session token."""
        if not token or not token.strip():
            return True
        self._ensure_ready()
        clean_token = token.strip()
        token_hash = _hash_session_token(clean_token)
        if self._use_mongo and self._database is not None:
            self._database["sessions"].delete_many({"_id": {"$in": [token_hash, clean_token]}})
        else:
            try:
                with self._connect_sqlite() as conn:
                    conn.execute("DELETE FROM sessions WHERE token = ? OR token = ?", (token_hash, clean_token))
                    conn.commit()
            except Exception as exc:
                logger.error("Error during session logout: %s", exc)
                return False
        return True


# Global singleton instance
auth_service = LocalAuthService()
