"""
Regression tests for ConversationRouter LLM gateway API-key resolution,
Bearer Authorization header construction, error handling, and secret safety.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from unittest import mock

import pytest
import requests

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
for _p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backend.router.conversation_router import ConversationRouter  # noqa: E402


def _make_router(monkeypatch: pytest.MonkeyPatch, primary: str | None, fallback: str | None) -> ConversationRouter:
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    monkeypatch.delenv("INFERENCE_GATEWAY_API_KEY", raising=False)
    if primary is not None:
        monkeypatch.setenv("UNIGURU_LLM_API_KEY", primary)
    if fallback is not None:
        monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", fallback)
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://uniguru-inference-gateway:8001/v1/chat/completions")
    return ConversationRouter()


def test_gateway_key_takes_priority_over_legacy_key_for_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, "stale-legacy-key", "gateway-test-key")
    assert router._llm_api_key == "gateway-test-key"


def test_legacy_key_takes_priority_for_non_gateway_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_ENVIRONMENT", raising=False)
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://custom-llm.internal:9000/generate")
    monkeypatch.setenv("UNIGURU_LLM_API_KEY", "legacy-test-key")
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gateway-test-key")
    router = ConversationRouter()
    assert router._llm_api_key == "legacy-test-key"


def test_gateway_key_fallback_used_when_primary_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, None, "fallback-test-key")
    assert router._llm_api_key == "fallback-test-key"


def test_only_primary_key_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, "primary-test-key", None)
    assert router._llm_api_key == "primary-test-key"


def test_neither_key_exists_produces_empty_string_and_no_bearer_header(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, None, None)
    assert router._llm_api_key == ""

    mock_resp = mock.MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "Hello from Qwen"}}]}

    with mock.patch("backend.router.conversation_router.requests.post", return_value=mock_resp) as post_mock:
        result = router._request_llm("Tell me a story", session_id="s1")

    assert result["answer"] == "Hello from Qwen"
    sent_headers = post_mock.call_args.kwargs["headers"]
    assert "Authorization" not in sent_headers


def test_authorization_header_constructed_with_fallback_key(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, None, "fallback-test-key")

    mock_resp = mock.MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "Gateway reply"}}]}

    with mock.patch("backend.router.conversation_router.requests.post", return_value=mock_resp) as post_mock:
        result = router._request_llm("Explain gravity", session_id="s2")

    assert result["answer"] == "Gateway reply"
    assert post_mock.call_args.args[0] == "http://uniguru-inference-gateway:8001/v1/chat/completions"
    sent_headers = post_mock.call_args.kwargs["headers"]
    assert sent_headers["Authorization"] == "Bearer fallback-test-key"
    assert sent_headers["Content-Type"] == "application/json"


@pytest.mark.parametrize("status_code", [401, 403, 502, 503, 504])
def test_secret_safety_and_http_error_diagnostics(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    status_code: int,
) -> None:
    secret_key = "fallback-test-key-do-not-leak"
    router = _make_router(monkeypatch, None, secret_key)

    err_resp = mock.MagicMock()
    err_resp.status_code = status_code
    http_err = requests.exceptions.HTTPError(f"{status_code} Server Error", response=err_resp)
    err_resp.raise_for_status.side_effect = http_err

    with caplog.at_level(logging.WARNING, logger="uniguru.conversation_router"):
        with mock.patch("backend.router.conversation_router.requests.post", return_value=err_resp):
            result = router._request_llm("Unanswered topic xyzzy", session_id="s3")

    assert result["reason"] == "ROUTE_LLM request to configured endpoint failed."
    assert f"status={status_code}" in caplog.text
    assert secret_key not in caplog.text
    assert "Bearer" not in caplog.text
    assert secret_key not in result["governance_reason"]
    assert secret_key not in result["answer"]


def test_secret_safety_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_key = "fallback-test-key-timeout-safe"
    router = _make_router(monkeypatch, None, secret_key)

    with caplog.at_level(logging.WARNING, logger="uniguru.conversation_router"):
        with mock.patch(
            "backend.router.conversation_router.requests.post",
            side_effect=requests.exceptions.ReadTimeout("timed out"),
        ):
            result = router._request_llm("Unanswered topic xyzzy", session_id="s4")

    assert result["reason"] == "ROUTE_LLM request to configured endpoint failed."
    assert "ReadTimeout" in caplog.text
    assert secret_key not in caplog.text
    assert "Bearer" not in caplog.text
    assert secret_key not in result["governance_reason"]


def test_obsolete_ollama_url_and_model_overridden_when_gateway_key_present(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gw-prod-dummy-key")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://localhost:11434/api/generate")
    monkeypatch.setenv("UNIGURU_LLM_MODEL", "llama2")

    router = ConversationRouter()
    assert router._llm_url == "http://uniguru-inference-gateway:8001/v1/chat/completions"
    assert router._llm_model == "uniguru-qwen2.5-7b-edu"
    assert router._llm_api_key == "gw-prod-dummy-key"

    mock_resp = mock.MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "Tokyo is the capital of Japan."}}]}

    with mock.patch("backend.router.conversation_router.requests.post", return_value=mock_resp) as post_mock:
        result = router._request_llm("What is the capital of Japan?", session_id="s-qwen")

    assert result["answer"] == "Tokyo is the capital of Japan."
    assert post_mock.call_args.args[0] == "http://uniguru-inference-gateway:8001/v1/chat/completions"
    sent_payload = post_mock.call_args.kwargs["json"]
    assert sent_payload["model"] == "uniguru-qwen2.5-7b-edu"
    assert sent_payload["stream"] is False
    assert sent_payload["messages"][-1] == {"role": "user", "content": "What is the capital of Japan?"}
    assert post_mock.call_args.kwargs["headers"]["Authorization"] == "Bearer gw-prod-dummy-key"


def test_local_dev_ollama_preserved_when_no_gateway_key_and_not_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    monkeypatch.delenv("INFERENCE_GATEWAY_API_KEY", raising=False)
    monkeypatch.delenv("UNIGURU_ENVIRONMENT", raising=False)
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://localhost:11434/api/generate")
    monkeypatch.setenv("UNIGURU_LLM_MODEL", "llama2")

    router = ConversationRouter()
    assert router._llm_url == "http://localhost:11434/api/generate"
    assert router._llm_model == "llama2"


def test_missing_gateway_credentials_in_production_returns_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    monkeypatch.delenv("INFERENCE_GATEWAY_API_KEY", raising=False)
    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "production")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://uniguru-inference-gateway:8001/v1/chat/completions")

    router = ConversationRouter()
    assert router._missing_gateway_credentials is True
    with mock.patch("backend.router.conversation_router.requests.post") as post_mock:
        result = router._request_llm("What is the capital of Japan?", session_id="s-nocred")

    post_mock.assert_not_called()
    assert result["reason"] == "ROUTE_LLM gateway authentication credentials are missing."
    assert "missing" in result["governance_reason"].lower()


def test_gateway_empty_or_malformed_json_and_connection_error_handled(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_router(monkeypatch, None, "gw-test-key")

    bad_json_resp = mock.MagicMock()
    bad_json_resp.status_code = 200
    bad_json_resp.raise_for_status.return_value = None
    bad_json_resp.json.side_effect = ValueError("Expecting value")
    with mock.patch("backend.router.conversation_router.requests.post", return_value=bad_json_resp):
        res_bad = router._request_llm("Unanswered topic xyzzy", session_id="s-badjson")
    assert res_bad["reason"] == "ROUTE_LLM request to configured endpoint failed."

    with mock.patch(
        "backend.router.conversation_router.requests.post",
        side_effect=requests.exceptions.ConnectionError("Connection refused"),
    ):
        res_conn = router._request_llm("Unanswered topic xyzzy", session_id="s-conn")
    assert res_conn["reason"] == "ROUTE_LLM request to configured endpoint failed."


def test_timeout_honors_read_timeout_env_in_gateway_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_LLM_TIMEOUT_SECONDS", raising=False)
    monkeypatch.setenv("UNIGURU_LLM_READ_TIMEOUT", "180.0")
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gw-key")
    router = ConversationRouter()
    assert router._llm_timeout == 180.0


def test_central_orchestrator_overrides_obsolete_ollama_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.intelligence.central_orchestrator import CentralOrchestrator

    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gw-orch-key")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://localhost:11434/api/generate")
    monkeypatch.setenv("UNIGURU_LLM_MODEL", "llama2")

    orch = CentralOrchestrator()
    assert orch.llm_url == "http://uniguru-inference-gateway:8001/v1/chat/completions"
    assert orch.llm_model == "uniguru-qwen2.5-7b-edu"
    assert orch.llm_api_key == "gw-orch-key"


def test_gateway_default_timeout_and_connect_read_tuple(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNIGURU_LLM_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("UNIGURU_LLM_READ_TIMEOUT", raising=False)
    monkeypatch.delenv("UNIGURU_LLM_CONNECT_TIMEOUT", raising=False)
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gw-timeout-key")

    router = ConversationRouter()
    assert router._llm_connect_timeout == 3.0
    assert router._llm_timeout == 180.0

    mock_resp = mock.MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "Roots are 1.5 and 1."}}]}

    def slow_but_ok(*_args, **kwargs):
        assert kwargs["timeout"] == (3.0, 180.0)
        return mock_resp

    with mock.patch("backend.router.conversation_router.requests.post", side_effect=slow_but_ok):
        result = router._request_llm("Find roots of 2x^2 - 5x + 3 = 0", session_id="s-slow")

    assert result["answer"] == "Roots are 1.5 and 1."
    assert result["reason"] == "ROUTE_LLM policy applied via configured LLM endpoint."


def test_orchestrator_does_not_retry_on_read_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.intelligence.central_orchestrator import CentralOrchestrator

    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "gw-orch-timeout")
    monkeypatch.setenv("UNIGURU_LLM_MAX_RETRIES", "2")
    orch = CentralOrchestrator()

    with mock.patch(
        "backend.intelligence.central_orchestrator.requests.post",
        side_effect=requests.exceptions.ReadTimeout("slow generation"),
    ) as post_mock:
        answer = orch._call_qwen([{"role": "user", "content": "Prime Minister of India"}], query="Prime Minister of India")

    assert post_mock.call_count == 1
    assert "offline or unavailable" in answer.lower()


def test_frontend_chat_timeout_exceeds_backend_budget() -> None:
    api_comm = (_PROJECT_ROOT / "frontend" / "src" / "helpers" / "api-communicator.tsx").read_text(encoding="utf-8")
    assert "CHAT_REQUEST_TIMEOUT_MS" in api_comm
    assert "185000" in api_comm
    assert "{ timeout: CHAT_REQUEST_TIMEOUT_MS }" in api_comm
