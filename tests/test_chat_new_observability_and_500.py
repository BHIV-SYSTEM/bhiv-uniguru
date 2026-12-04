"""
Regression tests for /chat/new HTTP 500 observability, request_id consistency,
PDF extracted-text indexing resilience, and error-path safety.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest
from fastapi.testclient import TestClient

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
for _p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backend.retrieval.document_rag_manager import DocumentRAGManager  # noqa: E402
from backend.retrieval.document_store import DocumentMetadataStore  # noqa: E402


class _StubEmbedder:
    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
        vecs = []
        for idx, _ in enumerate(texts):
            v = np.zeros(8, dtype=np.float32)
            v[idx % 8] = 1.0
            vecs.append(v)
        return np.array(vecs, dtype=np.float32)


def _setup_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import backend.service.api as api_mod
    import backend.retrieval.document_rag_manager as drm_mod

    store = DocumentMetadataStore(sqlite_path=tmp_path / "docs.db")
    mgr = DocumentRAGManager(store=store)
    mgr._embedder = _StubEmbedder()

    monkeypatch.setattr(drm_mod, "_document_rag_manager", mgr)
    monkeypatch.setattr(drm_mod, "UPLOAD_DOCS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(
        api_mod,
        "_require_user_identity",
        lambda req: {
            "id": req.headers.get("X-Test-User", "user-a"),
            "email": "a@test.local",
            "name": "User A",
        },
    )
    return api_mod, mgr, TestClient(api_mod.app, raise_server_exceptions=False)


def test_1_successful_chat_new_and_pdf_extracted_text_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api_mod, mgr, client = _setup_client(tmp_path, monkeypatch)

    with mock.patch.object(
        api_mod.conversation_router,
        "route_query",
        return_value={"answer": "PDF summary ok.", "source_type": "uploaded_document", "verification_status": "VERIFIED"},
    ) as rq_mock:
        res = client.post(
            "/chat/new",
            json={"message": "Summarize this\n\n[PDF: ../../weird:name?.pdf]\nThis is extracted PDF content with enough length."},
            headers={"X-Test-User": "user-a", "X-Request-ID": "11111111-1111-4111-8111-111111111111"},
        )

    assert res.status_code == 200
    assert res.headers.get("X-Request-ID") == "11111111-1111-4111-8111-111111111111"
    assert res.json()["aiResponse"]["content"] == "PDF summary ok."
    assert rq_mock.call_args.kwargs["context"]["has_session_documents"] is True
    chat_id = res.json()["chat"]["id"]
    assert len(mgr.get_session_documents(chat_id)) == 1


def test_2_unhandled_500_preserves_request_id_across_response_and_logs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    api_mod, _, client = _setup_client(tmp_path, monkeypatch)
    structured_calls = []

    class _FakeStructuredLogger:
        def log_request(self, **kwargs):
            structured_calls.append(kwargs)

    monkeypatch.setattr(api_mod, "_structured_logger", _FakeStructuredLogger())
    monkeypatch.setattr(api_mod.guru_storage, "get_user_gurus", mock.MagicMock(side_effect=TypeError("boom internal state")))

    with caplog.at_level(logging.ERROR):
        res = client.post(
            "/chat/new",
            json={"message": "SECRET_PROMPT_SHOULD_NOT_LEAK"},
            headers={"X-Test-User": "user-a"},
        )

    assert res.status_code == 500
    body = res.json()
    assert body["detail"] == "An internal error occurred."
    req_id = body["request_id"]
    assert req_id
    assert res.headers.get("X-Request-ID") == req_id
    assert "TypeError" not in body["detail"]
    assert "SECRET_PROMPT_SHOULD_NOT_LEAK" not in caplog.text
    assert f"request_id={req_id}" in caplog.text
    assert "error_type=TypeError" in caplog.text
    assert len(structured_calls) == 1
    assert structured_calls[0]["request_id"] == req_id
    assert structured_calls[0]["status_code"] == 500
    assert structured_calls[0]["error_class"] == "internal_error"


def test_3_pdf_indexing_runtime_error_returns_503_with_request_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    api_mod, mgr, client = _setup_client(tmp_path, monkeypatch)
    monkeypatch.setattr(mgr, "index_raw_text", mock.MagicMock(side_effect=RuntimeError("embedder unavailable")))

    with caplog.at_level(logging.ERROR):
        res = client.post(
            "/chat/new",
            json={"message": "Summarize\n\n[PDF: sample.pdf]\nLong enough extracted text from /feature/pdf/r."},
            headers={"X-Test-User": "user-a", "X-Request-ID": "22222222-2222-4222-8222-222222222222"},
        )

    assert res.status_code == 503
    assert res.headers.get("X-Request-ID") == "22222222-2222-4222-8222-222222222222"
    assert "RuntimeError" in res.json()["detail"]
    assert "request_id=22222222-2222-4222-8222-222222222222" in caplog.text


def test_4_malformed_or_none_route_query_response_handled_gracefully(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api_mod, _, client = _setup_client(tmp_path, monkeypatch)
    monkeypatch.setattr(api_mod.language_adapter, "localize_response", lambda resp, **kwargs: None)

    with mock.patch.object(api_mod.conversation_router, "route_query", return_value={"answer": "ok"}):
        res = client.post("/chat/new", json={"message": "Explain gravity"}, headers={"X-Test-User": "user-a"})

    assert res.status_code == 200
    assert res.json()["aiResponse"]["content"] == "I could not generate a response."


def test_5_session_isolation_preserved_on_chat_new(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api_mod, mgr, client = _setup_client(tmp_path, monkeypatch)
    with mock.patch.object(api_mod.conversation_router, "route_query", return_value={"answer": "ok"}):
        created = client.post(
            "/chat/new",
            json={"message": "Check\n\n[PDF: owner_a.pdf]\nPrivate content belonging to user A."},
            headers={"X-Test-User": "user-a"},
        )
    assert created.status_code == 200
    chat_id = created.json()["chat"]["id"]

    res_b = client.post(
        "/chat/new",
        json={"chatId": chat_id, "message": "Read user A chat"},
        headers={"X-Test-User": "user-b"},
    )
    assert res_b.status_code == 404
    chunks_b, _ = mgr.retrieve_chunks_with_diagnostics("Private", session_id=chat_id, authenticated_user_id="user-b")
    assert chunks_b == []


def test_6_invalid_x_request_id_rejected_and_replaced_with_uuid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import uuid as _uuid

    api_mod, _, client = _setup_client(tmp_path, monkeypatch)
    structured_calls = []

    class _FakeStructuredLogger:
        def log_request(self, **kwargs):
            structured_calls.append(kwargs)

    monkeypatch.setattr(api_mod, "_structured_logger", _FakeStructuredLogger())
    monkeypatch.setattr(api_mod.guru_storage, "get_user_gurus", mock.MagicMock(side_effect=RuntimeError("boom")))

    malicious_id = "bad-id-inject-attempt"
    with caplog.at_level(logging.ERROR):
        res = client.post(
            "/chat/new",
            json={"message": "Hello"},
            headers={"X-Test-User": "user-a", "X-Request-ID": malicious_id},
        )

    assert res.status_code == 500
    body = res.json()
    req_id = body["request_id"]
    assert req_id != malicious_id
    parsed = _uuid.UUID(req_id)
    assert str(parsed) == req_id
    assert res.headers.get("X-Request-ID") == req_id
    assert malicious_id not in caplog.text
    assert f"request_id={req_id}" in caplog.text
    assert len(structured_calls) == 1
    assert structured_calls[0]["request_id"] == req_id
