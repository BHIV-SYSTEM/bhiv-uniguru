"""
Security Remediation Regression Test Suite.
Tests P0, P1, P2, and P3 fixes against real FastAPI TestClient, LocalAuthService,
and Bridge JWT helpers using isolated temporary SQLite databases.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.bridge import auth as bridge_auth
from backend.service import api as api_module
from backend.service.auth_service import LocalAuthService, _hash_session_token


@pytest.fixture
def isolated_auth(tmp_path, monkeypatch):
    db_path = tmp_path / "test_users.sqlite3"
    svc = LocalAuthService(database=None, legacy_db_path=db_path)
    monkeypatch.setattr(api_module, "auth_service", svc)
    monkeypatch.setattr(api_module, "_DEMO_AUTH_ENABLED", False)
    return svc, db_path


@pytest.fixture
def client(isolated_auth, monkeypatch):
    monkeypatch.setattr(api_module, "_API_AUTH_REQUIRED", True)
    monkeypatch.setattr(api_module, "_API_TOKENS", {"valid-service-token-123"})
    with api_module._BUCKET_LOCK:
        api_module._RATE_LIMIT_BUCKET.clear()
    return TestClient(api_module.app)


# ---------------------------------------------------------------------------
# P0: Google OAuth Signature & Claims Verification (SEC-001)
# ---------------------------------------------------------------------------
def test_google_oauth_rejects_forged_unsigned_jwt(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    header = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode().rstrip("=")
    payload = base64.urlsafe_b64encode(
        b'{"sub":"victim_sub","email":"victim@example.com","name":"Victim"}'
    ).decode().rstrip("=")
    forged_jwt = f"{header}.{payload}.fake_sig"

    resp = client.post("/auth/google/token", json={"token": forged_jwt})
    assert resp.status_code == 401


def test_google_oauth_rejects_bad_issuer_and_unverified_email(isolated_auth, monkeypatch):
    svc, _ = isolated_auth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")

    with patch(
        "google.oauth2.id_token.verify_oauth2_token",
        return_value={"iss": "evil.example.com", "sub": "1", "email": "a@b.com", "email_verified": True},
    ):
        with pytest.raises(ValueError, match="issuer"):
            svc.verify_google_token("valid.looking.jwt")

    with patch(
        "google.oauth2.id_token.verify_oauth2_token",
        return_value={"iss": "https://accounts.google.com", "sub": "1", "email": "a@b.com", "email_verified": False},
    ):
        with pytest.raises(ValueError, match="not verified"):
            svc.verify_google_token("valid.looking.jwt")


def test_google_oauth_valid_verified_token_succeeds(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    with patch(
        "google.oauth2.id_token.verify_oauth2_token",
        return_value={
            "iss": "https://accounts.google.com",
            "sub": "google_12345",
            "email": "student@uniguru.edu",
            "email_verified": True,
            "name": "Student",
        },
    ):
        resp = client.post("/auth/google/token", json={"token": "signed.google.jwt"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["email"] == "student@uniguru.edu"
    assert data["token"]


# ---------------------------------------------------------------------------
# P0 & P1: Upload Path Traversal, Signatures, Size Limits & Auth (SEC-002/003)
# ---------------------------------------------------------------------------
def _signup_and_headers(client: TestClient, email: str = "u1@test.local") -> dict:
    r = client.post(
        "/user/signup",
        json={"name": "Tester", "email": email, "password": "StrongPass_2026!"},
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_feature_endpoints_require_authentication(client):
    assert client.post("/feature/pdf/r", files={"pdf": ("a.pdf", b"%PDF-1.4\n", "application/pdf")}).status_code == 401
    assert client.post("/feature/document/extract", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 401
    assert client.post("/feature/image/s", files={"image": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")}).status_code == 401
    assert client.post("/feedback", json={"query": "q", "answer": "a"}).status_code == 401
    assert client.post("/rag/debug", json={"query": "test"}).status_code == 401


@pytest.mark.parametrize(
    "bad_name",
    ["../../evil.txt", "..\\..\\evil.txt", "/etc/passwd.txt", "C:\\temp\\evil.txt", "bad\x00.txt"],
)
def test_upload_rejects_path_traversal(tmp_path, bad_name):
    import asyncio
    from io import BytesIO
    from fastapi import HTTPException, UploadFile

    uf = UploadFile(filename=bad_name, file=BytesIO(b"safe text content"))
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(api_module._save_upload_safely(uf, tmp_path, api_module._DOC_EXTRACT_EXTENSIONS))
    assert exc_info.value.status_code == 400


def test_upload_endpoint_rejects_http_traversal(client):
    headers = _signup_and_headers(client, "trav@test.local")
    resp = client.post(
        "/feature/document/extract",
        headers=headers,
        files={"file": ("../../evil.txt", b"safe text content", "text/plain")},
    )
    assert resp.status_code == 400


def test_upload_rejects_executable_and_signature_mismatch(client):
    headers = _signup_and_headers(client, "sig@test.local")
    # Disallowed extension
    r_exe = client.post(
        "/feature/document/extract",
        headers=headers,
        files={"file": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert r_exe.status_code == 400

    # Signature mismatch: non-PDF bytes with .pdf extension
    r_fake_pdf = client.post(
        "/feature/pdf/r",
        headers=headers,
        files={"pdf": ("fake.pdf", b"NOT A REAL PDF", "application/pdf")},
    )
    assert r_fake_pdf.status_code == 400


def test_upload_enforces_25mb_streaming_limit(client, monkeypatch):
    headers = _signup_and_headers(client, "big@test.local")
    monkeypatch.setattr(api_module, "_MAX_UPLOAD_BYTES", 1024)  # 1 KB limit in test
    r_big = client.post(
        "/feature/document/extract",
        headers=headers,
        files={"file": ("big.txt", b"A" * 2048, "text/plain")},
    )
    assert r_big.status_code == 413


def test_legitimate_text_upload_succeeds(client):
    headers = _signup_and_headers(client, "okdoc@test.local")
    r_ok = client.post(
        "/feature/document/extract",
        headers=headers,
        files={"file": ("notes.txt", b"Photosynthesis converts light energy.", "text/plain")},
    )
    assert r_ok.status_code == 200
    assert "Photosynthesis" in r_ok.json()["extractedText"]


def test_feedback_uses_verified_token_identity(client):
    headers = _signup_and_headers(client, "fb@test.local")
    with patch("memory.user_memory_store.get_user_memory_store") as mock_store:
        mock_store.return_value.record_feedback.return_value = type("F", (), {"feedback_id": "fb_1"})()
        r = client.post(
            "/feedback",
            headers={**headers, "X-User-Id": "spoofed-victim"},
            json={"userId": "spoofed-victim", "query": "q", "answer": "a"},
        )
        assert r.status_code == 200
        called_uid = mock_store.return_value.record_feedback.call_args.kwargs["user_id"]
        assert called_uid != "spoofed-victim"


# ---------------------------------------------------------------------------
# P1: Bridge JWT Secret Validation (SEC-004)
# ---------------------------------------------------------------------------
def test_bridge_jwt_rejects_missing_or_weak_secret(monkeypatch):
    monkeypatch.setenv("BRIDGE_USER_ID", "bridge-1")
    for bad_secret in ("", "dev-secret", "too-short-secret"):
        monkeypatch.setenv("JWT_SECRET", bad_secret)
        with pytest.raises(RuntimeError):
            bridge_auth.generate_bridge_token()

    strong_secret = "A" * 40
    monkeypatch.setenv("JWT_SECRET", strong_secret)
    tok = bridge_auth.generate_bridge_token()
    claims = bridge_auth.verify_bridge_token(tok)
    assert claims["id"] == "bridge-1"
    assert claims["role"] == "admin"


# ---------------------------------------------------------------------------
# P1 & P3: Session Hashing, Expiration & Password Policy (SEC-005 / 6.1)
# ---------------------------------------------------------------------------
def test_session_tokens_hashed_and_expire_and_password_policy(isolated_auth):
    svc, db_path = isolated_auth

    # Weak/short password rejected
    with pytest.raises(ValueError, match="10 characters"):
        svc.signup_with_email("weak@test.local", "short", "Weak")
    with pytest.raises(ValueError, match="common or weak"):
        svc.signup_with_email("weak@test.local", "password123", "Weak")

    res = svc.signup_with_email("sec@test.local", "StrongPass_2026!", "Sec User")
    raw_token = res["token"]
    expected_hash = _hash_session_token(raw_token)

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT token, expires_at FROM sessions").fetchone()
        assert row is not None
        assert row[0] == expected_hash
        assert row[0] != raw_token
        assert row[1] is not None

    assert svc.verify_token(raw_token) is not None

    # Force expiration -> verify_token must reject & delete
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE sessions SET expires_at = ? WHERE token = ?", (past, expected_hash))
        conn.commit()
    assert svc.verify_token(raw_token) is None


# ---------------------------------------------------------------------------
# P1 & P2: Rate Limiting, Service Auth Bypass Removal & Security Headers
# ---------------------------------------------------------------------------
def test_auth_rate_limiting_and_security_headers(client, monkeypatch):
    monkeypatch.setattr(api_module, "_AUTH_RATE_LIMIT_MAX_REQUESTS", 3)
    for _ in range(3):
        r = client.post("/user/login", json={"email": "x@y.com", "password": "wrongpassword"})
        assert r.status_code == 401
        assert r.headers.get("X-Content-Type-Options") == "nosniff"
        assert r.headers.get("X-Frame-Options") == "DENY"
        assert r.headers.get("Cache-Control") == "no-store"

    r_limited = client.post("/user/login", json={"email": "x@y.com", "password": "wrongpassword"})
    assert r_limited.status_code == 429
    assert "Retry-After" in r_limited.headers


def test_service_auth_not_bypassed_in_pytest(client):
    r_unauth = client.post("/ask", json={"query": "hello"})
    assert r_unauth.status_code == 401

    r_bad_rag = client.post("/new_rag", json={"query": "hello"}, headers={"Authorization": "Bearer wrong"})
    assert r_bad_rag.status_code == 401
