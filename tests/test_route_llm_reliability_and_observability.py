"""
Regression tests for ROUTE_LLM Qwen routing, explicit fallback metadata,
bounded transient retries, safe observability, and concurrency isolation.
"""

from __future__ import annotations

import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import pytest
import requests

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
for _p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backend.intelligence.central_orchestrator import CentralOrchestrator  # noqa: E402
from backend.intelligence.orchestration_contract import ConversationContext  # noqa: E402
from backend.intelligence.tools.computation_tool import ComputationTool  # noqa: E402
from backend.router.conversation_router import ConversationRouter  # noqa: E402


def _make_gateway_router(monkeypatch: pytest.MonkeyPatch) -> ConversationRouter:
    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "production")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://uniguru-inference-gateway:8001/v1/chat/completions")
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "super-secret-gw-key-12345")
    monkeypatch.setenv("UNIGURU_LLM_MAX_RETRIES", "1")
    return ConversationRouter()


def _ok_openai_response(text: str) -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"choices": [{"message": {"content": text}}]}
    resp.raise_for_status.return_value = None
    return resp


@pytest.mark.parametrize(
    "prompt",
    [
        "What is Python?",
        "What is gravity?",
        "Explain photosynthesis.",
        "Write Python code to find prime numbers.",
        "Explain how a CNN works.",
    ],
)
def test_successful_qwen_response_never_replaced_by_canned_content(
    monkeypatch: pytest.MonkeyPatch, prompt: str
) -> None:
    router = _make_gateway_router(monkeypatch)
    expected = f"LIVE_QWEN_ANSWER::{prompt}"
    with mock.patch("backend.router.conversation_router.requests.post", return_value=_ok_openai_response(expected)) as post_mock:
        res = router.route_query(prompt, context={"session_id": "s-ok", "caller": "u1", "request_id": "req-ok"})

    assert post_mock.call_count == 1
    assert res["answer"] == expected
    assert res["fallback_used"] is False
    assert res["source_type"] == "llm_general_knowledge"
    assert res["observability"]["qwen_called"] is True
    assert res["observability"]["response_source"] == "qwen"
    assert res["observability"]["gateway_host"] == "uniguru-inference-gateway"
    sent_payload = post_mock.call_args.kwargs["json"]
    assert "temperature" in sent_payload and "top_p" in sent_payload


def test_http_503_retries_once_then_returns_explicit_fallback(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    router = _make_gateway_router(monkeypatch)
    err_resp = mock.MagicMock()
    err_resp.status_code = 503
    err_resp.raise_for_status.side_effect = requests.exceptions.HTTPError("503 Service Unavailable", response=err_resp)

    with caplog.at_level(logging.INFO):
        with mock.patch("backend.router.conversation_router.requests.post", return_value=err_resp) as post_mock:
            res = router.route_query("What is gravity?", context={"session_id": "s503", "caller": "u1", "request_id": "req-503"})

    assert post_mock.call_count == 2
    assert "fundamental force of attraction" not in res["answer"].lower()
    assert "unavailable" in res["answer"].lower()
    assert res["fallback_used"] is True
    assert res["source_type"] == "hardcoded_fallback"
    assert res["fallback_reason"] == "http_503"
    assert res["observability"]["inference_attempts"] == 2
    assert res["observability"]["http_status"] == 503
    assert "super-secret-gw-key-12345" not in caplog.text
    assert "What is gravity?" not in caplog.text


def test_http_504_retries_once_and_marks_gateway_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_gateway_router(monkeypatch)
    err_resp = mock.MagicMock()
    err_resp.status_code = 504
    err_resp.raise_for_status.side_effect = requests.exceptions.HTTPError("504 Gateway Timeout", response=err_resp)

    with mock.patch("backend.router.conversation_router.requests.post", return_value=err_resp) as post_mock:
        res = router.route_query("What is Python?", context={"session_id": "s504", "caller": "u1"})

    assert post_mock.call_count == 2
    assert "high-level" not in res["answer"].lower()
    assert res["fallback_used"] is True
    assert res["source_type"] == "hardcoded_fallback"
    assert res["fallback_reason"] == "http_504"
    assert res["observability"]["timeout_category"] == "gateway_timeout"


def test_http_401_does_not_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_gateway_router(monkeypatch)
    err_resp = mock.MagicMock()
    err_resp.status_code = 401
    err_resp.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Unauthorized", response=err_resp)

    with mock.patch("backend.router.conversation_router.requests.post", return_value=err_resp) as post_mock:
        res = router.route_query("What is Python?", context={"session_id": "s401", "caller": "u1"})

    assert post_mock.call_count == 1
    assert res["fallback_used"] is True
    assert res["source_type"] == "hardcoded_fallback"
    assert res["fallback_reason"] == "http_401"


@pytest.mark.parametrize(
    ("side_effect", "expected_reason"),
    [
        (requests.exceptions.ReadTimeout("read timed out"), "read_timeout"),
        (requests.exceptions.ConnectionError("connection refused"), "connection_error"),
    ],
)
def test_timeout_and_connection_failure_return_explicit_fallback(
    monkeypatch: pytest.MonkeyPatch, side_effect: Exception, expected_reason: str
) -> None:
    router = _make_gateway_router(monkeypatch)
    with mock.patch("backend.router.conversation_router.requests.post", side_effect=side_effect):
        res = router.route_query("What is gravity?", context={"session_id": "serr", "caller": "u1"})

    assert "fundamental force" not in res["answer"].lower()
    assert "unavailable" in res["answer"].lower()
    assert res["fallback_used"] is True
    assert res["source_type"] == "hardcoded_fallback"
    assert res["fallback_reason"] == expected_reason


def test_empty_response_and_missing_credentials_return_explicit_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_gateway_router(monkeypatch)
    with mock.patch("backend.router.conversation_router.requests.post", return_value=_ok_openai_response("   ")):
        res_empty = router.route_query("What is Python?", context={"session_id": "sempty", "caller": "u1"})

    assert res_empty["fallback_used"] is True
    assert res_empty["source_type"] == "hardcoded_fallback"
    assert res_empty["fallback_reason"] == "empty_response"

    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "production")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://uniguru-inference-gateway:8001/v1/chat/completions")
    monkeypatch.delenv("INFERENCE_GATEWAY_API_KEY", raising=False)
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    router_no_key = ConversationRouter()
    res_creds = router_no_key.route_query("What is gravity?", context={"session_id": "snokey", "caller": "u1"})

    assert res_creds["fallback_used"] is True
    assert res_creds["source_type"] == "hardcoded_fallback"
    assert res_creds["fallback_reason"] == "missing_gateway_credentials"
    assert res_creds["observability"]["qwen_called"] is False


def test_greetings_math_document_abstention_and_go_word_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_gateway_router(monkeypatch)

    greet = router.route_query("Hi", context={"session_id": "sg", "caller": "u1"})
    assert greet["source_type"] == "conversation"
    assert "Hello" in greet["answer"]

    math_res = ComputationTool()._run({"expression": "Calculate 15 * 12 + 8"}, ConversationContext(session_id="sm", user_id="u1"))
    assert math_res.success and math_res.output["result"] == "188"

    orch = CentralOrchestrator()
    abst = orch.orchestrate(
        "Summarize the attached document.",
        context=ConversationContext(session_id="sd", user_id="u1", metadata={"document_only": True}),
    )
    assert abst.decision == "abstain"

    go_demo = ConversationRouter._build_local_demo_answer("Where did she go today?")
    assert "Google" not in go_demo
    assert "Golang" not in go_demo


def test_concurrent_route_llm_requests_isolate_fallback_state(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _make_gateway_router(monkeypatch)

    def _mock_post(_url, json=None, **_kwargs):
        user_msg = json["messages"][-1]["content"]
        if "gravity" in user_msg.lower():
            resp = mock.MagicMock()
            resp.status_code = 503
            resp.raise_for_status.side_effect = requests.exceptions.HTTPError("503", response=resp)
            return resp
        return _ok_openai_response("REAL_PYTHON_CODE_ANSWER")

    with mock.patch("backend.router.conversation_router.requests.post", side_effect=_mock_post):
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_fail = pool.submit(router.route_query, "What is gravity?", {"session_id": "c1", "caller": "u1", "request_id": "r-fail"})
            f_ok = pool.submit(router.route_query, "Write Python code to find prime numbers.", {"session_id": "c2", "caller": "u2", "request_id": "r-ok"})
            r_fail = f_fail.result()
            r_ok = f_ok.result()

    assert r_fail["fallback_used"] is True
    assert r_fail["source_type"] == "hardcoded_fallback"
    assert r_ok["fallback_used"] is False
    assert r_ok["source_type"] == "llm_general_knowledge"
    assert r_ok["answer"] == "REAL_PYTHON_CODE_ANSWER"
