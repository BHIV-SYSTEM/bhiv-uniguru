"""
Regression tests for CentralOrchestrator end-to-end time budget, deterministic
planning fast-path, bounded correction budget guards, and structured observability.
"""

from __future__ import annotations

import json
import logging
import sys
import time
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
from backend.intelligence.orchestration_contract import (  # noqa: E402
    ConversationContext,
    VerificationStatus,
)


def _ok_openai_resp(content: str) -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"choices": [{"message": {"content": content}}]}
    return resp


def test_1_and_2_simple_factual_question_uses_single_qwen_call_and_deterministic_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    orch = CentralOrchestrator()
    assert orch.orchestration_timeout == 165.0

    with mock.patch("backend.intelligence.central_orchestrator.requests.post", return_value=_ok_openai_resp("Tokyo is the capital of Japan.")) as post_mock:
        resp = orch.orchestrate("What is the capital of Japan?")

    assert post_mock.call_count == 1
    assert resp.answer == "Tokyo is the capital of Japan."
    assert resp.debug_trace["qwen_calls"] == 1
    assert resp.debug_trace["status"] == "completed"


def test_3_complex_query_uses_llm_planning_when_budget_permits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    orch = CentralOrchestrator()

    plan_json = json.dumps({
        "intent": "DIRECT_EXPLANATION",
        "direct_llm_sufficient": True,
        "tool_calls": [],
        "reasoning": "Complex comparison plan.",
    })
    responses = [_ok_openai_resp(plan_json), _ok_openai_resp("Comparison complete.")]
    with mock.patch("backend.intelligence.central_orchestrator.requests.post", side_effect=responses) as post_mock:
        resp = orch.orchestrate("Compare classical mechanics and quantum mechanics step-by-step.")

    assert post_mock.call_count == 2
    assert resp.answer == "Comparison complete."
    assert resp.debug_trace["qwen_calls"] == 2


def test_4_correction_only_runs_when_verification_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    orch = CentralOrchestrator()

    call_idx = 0

    def _mock_verify(**_kwargs):
        nonlocal call_idx
        call_idx += 1
        from backend.intelligence.orchestration_contract import ClaimSupportStatus, VerificationDecision

        if call_idx == 1:
            return VerificationDecision(
                status=VerificationStatus.VERIFICATION_FAILED,
                claim_status=ClaimSupportStatus.UNSUPPORTED,
                confidence=0.2,
                citations=[],
                unsupported_claims=["Unverified claim"],
                explanation="Needs correction",
            )
        return VerificationDecision(
            status=VerificationStatus.VERIFIED,
            claim_status=ClaimSupportStatus.SUPPORTED,
            confidence=0.95,
            citations=[],
            unsupported_claims=[],
            explanation="Verified",
        )

    with mock.patch.object(orch.verifier, "verify_response", side_effect=_mock_verify):
        with mock.patch(
            "backend.intelligence.central_orchestrator.requests.post",
            side_effect=[_ok_openai_resp("Draft"), _ok_openai_resp("Corrected")],
        ) as post_mock:
            resp = orch.orchestrate("Explain photosynthesis.", max_correction_attempts=1)

    assert post_mock.call_count == 2
    assert resp.debug_trace["correction_attempts"] == 1
    assert resp.answer == "Corrected"


def test_5_correction_skipped_when_insufficient_budget_remains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    monkeypatch.setenv("UNIGURU_ORCHESTRATION_TIMEOUT_SECONDS", "0.2")
    orch = CentralOrchestrator()

    from backend.intelligence.orchestration_contract import ClaimSupportStatus, VerificationDecision

    fail_ver = VerificationDecision(
        status=VerificationStatus.VERIFICATION_FAILED,
        claim_status=ClaimSupportStatus.UNSUPPORTED,
        confidence=0.2,
        citations=[],
        unsupported_claims=["Unverified"],
        explanation="Failed",
    )

    def _slow_synth(*_args, **_kwargs):
        time.sleep(0.17)
        return _ok_openai_resp("Slow draft")

    with mock.patch.object(orch.verifier, "verify_response", return_value=fail_ver):
        with mock.patch("backend.intelligence.central_orchestrator.requests.post", side_effect=_slow_synth) as post_mock:
            resp = orch.orchestrate("Explain gravity.", max_correction_attempts=1)

    assert post_mock.call_count == 1
    assert resp.debug_trace["correction_attempts"] == 0
    assert resp.debug_trace["correction_skipped_budget"] is True


def test_6_and_7_budget_bounds_sequential_calls_and_returns_controlled_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    monkeypatch.setenv("UNIGURU_ORCHESTRATION_TIMEOUT_SECONDS", "0.35")
    orch = CentralOrchestrator()

    def _plan_uses_most_budget(*_args, **kwargs):
        # Verify request timeout is bounded by remaining budget (<= 0.35s)
        _, read_t = kwargs["timeout"]
        assert read_t <= 0.36
        time.sleep(0.20)
        return _ok_openai_resp(json.dumps({"intent": "DIRECT_EXPLANATION", "direct_llm_sufficient": True, "tool_calls": []}))

    def _synth_after_budget(*_args, **kwargs):
        _, read_t = kwargs["timeout"]
        assert read_t <= 0.16
        raise requests.exceptions.ReadTimeout("budget expired")

    with mock.patch(
        "backend.intelligence.central_orchestrator.requests.post",
        side_effect=[_plan_uses_most_budget, _synth_after_budget],
    ):
        resp = orch.orchestrate("Compare A and B step-by-step.")

    assert resp.debug_trace["qwen_calls"] <= 2
    assert resp.debug_trace["llm_fallback_used"] is True
    assert resp.to_dict()["routing"]["llm_fallback_used"] is True
    assert resp.to_dict()["routing"]["llm_provider"] == "deterministic_fallback"
    assert "offline or unavailable" in resp.answer.lower()


def test_8_math_tool_and_deterministic_calculation_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    orch = CentralOrchestrator()

    with mock.patch(
        "backend.intelligence.central_orchestrator.requests.post",
        return_value=_ok_openai_resp("Solving 2*x - 5 = 3 gives x = 4."),
    ) as post_mock:
        resp = orch.orchestrate("solve 2*x - 5 = 3")

    assert post_mock.call_count == 1
    assert "computation_tool" in resp.tools_used
    assert resp.verification_status == VerificationStatus.VERIFIED


def test_9_and_10_observability_logs_safe_and_no_duplicate_retry_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "super-secret-orch-key"
    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", secret)
    monkeypatch.setenv("UNIGURU_LLM_MAX_RETRIES", "2")
    orch = CentralOrchestrator()

    with caplog.at_level(logging.INFO, logger="uniguru.intelligence.central_orchestrator"):
        with mock.patch(
            "backend.intelligence.central_orchestrator.requests.post",
            side_effect=requests.exceptions.ReadTimeout("timed out"),
        ) as post_mock:
            ctx = ConversationContext(session_id="s1", user_id="u1", metadata={"trace_id": "req-abc-123"})
            resp = orch.orchestrate("Who was William Shakespeare?", context=ctx)

    assert post_mock.call_count == 1
    assert resp.debug_trace["request_id"] == "req-abc-123"
    assert resp.debug_trace["route"] == "ROUTE_UNIGURU"
    assert "planning_latency_ms" in resp.debug_trace
    assert "synthesis_latency_ms" in resp.debug_trace
    assert "correction_latency_ms" in resp.debug_trace
    assert "verification_latency_ms" in resp.debug_trace
    assert "remaining_budget_ms" in resp.debug_trace
    assert "request_id=req-abc-123" in caplog.text
    assert secret not in caplog.text
    assert "Shakespeare" not in caplog.text


def test_11_concurrent_requests_isolate_fallback_state(monkeypatch: pytest.MonkeyPatch) -> None:
    import concurrent.futures
    import threading

    monkeypatch.setenv("INFERENCE_GATEWAY_API_KEY", "test-gw-key")
    orch = CentralOrchestrator()
    barrier = threading.Barrier(2, timeout=5.0)

    def _mock_post(_url, json=None, **_kwargs):
        user_msg = str((json or {}).get("messages", [{}])[-1].get("content", ""))
        barrier.wait()
        if "FAIL_MARKER" in user_msg:
            raise requests.exceptions.ConnectionError("simulated failure")
        time.sleep(0.05)
        return _ok_openai_resp("Success answer from Qwen.")

    with mock.patch("backend.intelligence.central_orchestrator.requests.post", side_effect=_mock_post):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_fail = pool.submit(orch.orchestrate, "Explain FAIL_MARKER topic")
            f_ok = pool.submit(orch.orchestrate, "Explain SUCCESS_MARKER topic")
            resp_fail = f_fail.result(timeout=10.0)
            resp_ok = f_ok.result(timeout=10.0)

    assert resp_fail.debug_trace["llm_fallback_used"] is True
    assert resp_ok.debug_trace["llm_fallback_used"] is False
    assert resp_fail.to_dict()["routing"]["llm_provider"] == "deterministic_fallback"
    assert resp_ok.to_dict()["routing"]["llm_provider"] == "qwen"
    assert resp_ok.answer == "Success answer from Qwen."
    assert orch._last_synthesis_fallback is False
