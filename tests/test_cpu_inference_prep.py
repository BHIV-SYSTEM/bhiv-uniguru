"""
Unit and integration tests for UniGuru CPU Inference Infrastructure Preparation.
Uses mocked HTTP/upstream responses; requires zero real model weights.
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests
from fastapi.testclient import TestClient

from backend.intelligence.central_orchestrator import CentralOrchestrator
from backend.intelligence.orchestration_contract import ConversationContext
from inference.cpu_gateway import BoundedInferenceScheduler, create_gateway_app
from inference.gateway_config import CpuInferenceConfig
from inference.resource_monitor import ResourceSnapshot
from scripts.prepare_qwen_gguf import build_conversion_plan, check_output_safeguard


# ---------------------------------------------------------------------------
# 1. CentralOrchestrator Env Precedence, Auth, OpenAI Format & Observability
# ---------------------------------------------------------------------------

def test_orchestrator_env_precedence(monkeypatch):
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://gateway:8001/v1/chat/completions")
    monkeypatch.setenv("LOCAL_LLM_URL", "http://legacy-local:8001/generate")
    monkeypatch.setenv("LLM_ENDPOINT", "http://legacy-endpoint:8001/generate")
    orch = CentralOrchestrator()
    assert orch.llm_url == "http://gateway:8001/v1/chat/completions"

    monkeypatch.delenv("UNIGURU_LLM_URL")
    orch2 = CentralOrchestrator()
    assert orch2.llm_url == "http://legacy-local:8001/generate"

    monkeypatch.delenv("LOCAL_LLM_URL")
    orch3 = CentralOrchestrator()
    assert orch3.llm_url == "http://legacy-endpoint:8001/generate"


def test_production_overrides_loopback_qwen_endpoint(monkeypatch):
    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "production")
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://127.0.0.1:8001/generate")
    monkeypatch.delenv("UNIGURU_INFERENCE_GATEWAY_URL", raising=False)

    orch = CentralOrchestrator()

    assert orch.llm_url == "http://uniguru-inference-gateway:8001/v1/chat/completions"


def test_local_development_keeps_loopback_qwen_endpoint(monkeypatch):
    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "development")
    monkeypatch.delenv("INFERENCE_GATEWAY_API_KEY", raising=False)
    monkeypatch.delenv("UNIGURU_LLM_API_KEY", raising=False)
    monkeypatch.setenv("UNIGURU_LLM_URL", "http://127.0.0.1:8001/generate")

    orch = CentralOrchestrator()

    assert orch.llm_url == "http://127.0.0.1:8001/generate"


def test_orchestrator_invalid_url_fallback(monkeypatch):
    monkeypatch.delenv("UNIGURU_LLM_URL", raising=False)
    monkeypatch.delenv("LOCAL_LLM_URL", raising=False)
    monkeypatch.delenv("LLM_ENDPOINT", raising=False)
    orch = CentralOrchestrator(llm_url="ftp://invalid-host/bad")
    assert orch.llm_url == "http://127.0.0.1:8001/generate"


def test_orchestrator_openai_payload_auth_and_parsing():
    orch = CentralOrchestrator(
        llm_url="http://127.0.0.1:8001/v1/chat/completions",
        llm_api_key="test-internal-secret",
        llm_model="uniguru-qwen2.5-7b-edu",
    )
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "id": "chatcmpl-1",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "Photosynthesis converts light."}}],
    }

    with patch("backend.intelligence.central_orchestrator.requests.post", return_value=mock_resp) as post_mock:
        out = orch._call_qwen([{"role": "user", "content": "What is photosynthesis?"}], query="What is photosynthesis?")

    assert out == "Photosynthesis converts light."
    call_kwargs = post_mock.call_args.kwargs
    assert call_kwargs["headers"]["Authorization"] == "Bearer test-internal-secret"
    assert call_kwargs["json"]["model"] == "uniguru-qwen2.5-7b-edu"
    assert "query" not in call_kwargs["json"]
    assert orch.get_llm_metrics()["qwen_success"] == 1


def test_orchestrator_custom_response_compatibility():
    orch = CentralOrchestrator(llm_url="http://127.0.0.1:8001/generate")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"response": "Custom endpoint answer."}

    with patch("backend.intelligence.central_orchestrator.requests.post", return_value=mock_resp) as post_mock:
        out = orch._call_qwen([{"role": "user", "content": "Hi"}], query="Hi")

    assert out == "Custom endpoint answer."
    assert post_mock.call_args.kwargs["json"]["query"] == "Hi"
    assert orch.get_inference_health()["available"] is True


def test_orchestrator_connection_error_uses_fallback_and_marks_qwen_unavailable():
    orch = CentralOrchestrator(llm_url="http://uniguru-inference-gateway:8001/v1/chat/completions")
    orch.max_retries = 0

    with patch(
        "backend.intelligence.central_orchestrator.requests.post",
        side_effect=requests.ConnectionError("connection refused"),
    ):
        answer = orch._call_qwen(
            [{"role": "user", "content": "Explain gravity"}],
            query="Explain gravity",
        )

    assert answer
    assert orch._last_synthesis_fallback is True
    assert orch.get_inference_health()["status"] == "unavailable"
    assert orch.get_inference_health()["available"] is False
    assert orch.get_llm_metrics()["qwen_success"] == 0
    assert orch.get_llm_metrics()["fallback_activations"] == 1


def test_orchestrator_startup_health_probe_uses_model_readiness():
    orch = CentralOrchestrator(llm_url="http://uniguru-inference-gateway:8001/v1/chat/completions")
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"status": "ok", "inference_ready": True}

    with patch("backend.intelligence.central_orchestrator.requests.get", return_value=response) as get_mock:
        health = orch.check_inference_health()

    assert get_mock.call_args.args[0] == "http://uniguru-inference-gateway:8001/health"
    assert health["status"] == "ready"
    assert health["available"] is True


def test_orchestrator_startup_health_probe_skips_wildcard_bind_address():
    orch = CentralOrchestrator(llm_url="http://0.0.0.0:8001/generate")

    with patch("backend.intelligence.central_orchestrator.requests.get") as get_mock:
        health = orch.check_inference_health()

    get_mock.assert_not_called()
    assert health["status"] == "not_probed"
    assert health["available"] is None


def test_tokenizer_encoding_failure_logs_and_uses_character_fallback(caplog):
    orch = CentralOrchestrator(llm_url="http://127.0.0.1:8001/generate")
    orch._tokenizer_checked = True
    orch._tokenizer = MagicMock()
    orch._tokenizer.encode.side_effect = ValueError("encoding failed")

    with caplog.at_level(logging.WARNING, logger="uniguru.intelligence.central_orchestrator"):
        assert orch._count_tokens("abcdef") == 1

    assert "Tokenizer encoding failed (ValueError)" in caplog.text


def test_orchestrator_startup_health_probe_reports_connection_failure():
    orch = CentralOrchestrator(llm_url="http://uniguru-inference-gateway:8001/v1/chat/completions")

    with patch(
        "backend.intelligence.central_orchestrator.requests.get",
        side_effect=requests.ConnectionError("connection refused"),
    ):
        health = orch.check_inference_health()

    assert health["status"] == "unavailable"
    assert health["available"] is False
    assert health["error"] == "ConnectionError"


def test_orchestrator_retry_and_fallback_observability():
    orch = CentralOrchestrator(llm_url="http://127.0.0.1:8001/v1/chat/completions")
    orch.max_retries = 1

    fail_resp = MagicMock()
    fail_resp.status_code = 503
    fail_resp.text = "busy"

    with patch("backend.intelligence.central_orchestrator.requests.post", return_value=fail_resp) as post_mock:
        out = orch._call_qwen([{"role": "user", "content": "Explain gravity"}], query="Explain gravity")

    assert post_mock.call_count == 2  # 1 initial + 1 retry
    assert "currently offline or unavailable" in out
    metrics = orch.get_llm_metrics()
    assert metrics["queue_timeouts"] == 2
    assert metrics["qwen_failure"] == 1
    assert metrics["fallback_activations"] == 1
    assert orch._last_synthesis_fallback is True


def test_orchestrator_stream_qwen_openai_deltas_and_no_midstream_retry():
    orch = CentralOrchestrator(llm_url="http://127.0.0.1:8001/v1/chat/completions")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.__enter__ = MagicMock(return_value=mock_resp)
    mock_resp.__exit__ = MagicMock(return_value=False)
    mock_resp.iter_lines.return_value = [
        'data: {"choices":[{"delta":{"content":"Hello "}}]}',
        'data: {"choices":[{"delta":{"content":"world!"}}]}',
        "data: [DONE]",
    ]

    with patch("backend.intelligence.central_orchestrator.requests.post", return_value=mock_resp) as post_mock:
        chunks = list(orch.stream_qwen([{"role": "user", "content": "hi"}], query="hi"))

    assert chunks == ["Hello ", "world!"]
    assert post_mock.call_count == 1
    assert orch.get_llm_metrics()["qwen_success"] == 1


def test_orchestrator_stream_cancellation_metric():
    orch = CentralOrchestrator(llm_url="http://127.0.0.1:8001/v1/chat/completions")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.__enter__ = MagicMock(return_value=mock_resp)
    mock_resp.__exit__ = MagicMock(return_value=False)
    mock_resp.iter_lines.return_value = [
        'data: {"choices":[{"delta":{"content":"First "}}]}',
        'data: {"choices":[{"delta":{"content":"Second"}}]}',
    ]

    with patch("backend.intelligence.central_orchestrator.requests.post", return_value=mock_resp):
        gen = orch.stream_qwen([{"role": "user", "content": "hi"}], query="hi")
        assert next(gen) == "First "
        gen.close()

    assert orch.get_llm_metrics()["request_cancellations"] == 1


# ---------------------------------------------------------------------------
# 2. CPU Inference Gateway: Auth, Health, Ready, Queue, Concurrency & SSE
# ---------------------------------------------------------------------------

def _make_test_config(tmp_path: Path, model_exists: bool = True) -> CpuInferenceConfig:
    model_file = tmp_path / "model.gguf"
    if model_exists:
        model_file.write_bytes(b"GGUF_TEST_STUB")
    return CpuInferenceConfig(
        inference_backend="llama.cpp",
        quantization="Q4_K_M",
        model_storage_dir=str(tmp_path),
        model_path=str(model_file),
        llama_server_url="http://127.0.0.1:8080",
        llama_reload_url="",
        llama_ready_timeout_seconds=5.0,
        llama_server_bin="llama-server",
        cpu_threads=2,
        max_cpu_threads=4,
        parallel_slots=1,
        context_length=4096,
        max_tokens=1024,
        queue_capacity=2,
        queue_wait_timeout_seconds=0.1,
        generation_timeout_seconds=5.0,
        connect_timeout_seconds=1.0,
        health_check_interval_seconds=30,
        gateway_host="127.0.0.1",
        gateway_port=8001,
        api_key="gw-secret-token",
        auth_required=True,
        max_request_bytes=65536,
        min_available_memory_mb=64,
        model_update_enabled=False,
        model_update_interval_hours=24.0,
        model_update_startup_check=False,
        model_update_retention_count=3,
        model_update_retry_limit=3,
        model_update_timeout_seconds=1800,
        model_update_min_free_disk_gb=1.0,
        model_auto_deploy_enabled=True,
        model_rollback_enabled=True,
        model_allow_dual_activation=False,
        hf_model_repository="",
        hf_model_channel="production",
        hf_model_revision="",
        hf_token="",
    )


def test_gateway_auth_and_health_without_secrets(tmp_path):
    cfg = _make_test_config(tmp_path, model_exists=False)
    ok_snap = ResourceSnapshot(
        host_total_memory_bytes=64 * 1024**3,
        host_available_memory_bytes=32 * 1024**3,
        host_free_memory_bytes=10 * 1024**3,
        swap_total_bytes=4 * 1024**3,
        swap_free_bytes=3 * 1024**3,
        swap_used_bytes=1 * 1024**3,
        swap_used_ratio=0.25,
        cgroup_version="v2",
        cgroup_memory_limit_bytes=None,
        cgroup_memory_usage_bytes=None,
        effective_memory_limit_bytes=64 * 1024**3,
        effective_available_memory_bytes=32 * 1024**3,
        host_logical_cpus=4,
        cgroup_cpu_quota_cores=None,
        effective_cpu_cores=4.0,
        process_rss_bytes=100 * 1024**2,
        psi_memory_some_avg10=0.0,
        psi_memory_full_avg10=0.0,
        disk_total_bytes=200 * 1024**3,
        disk_free_bytes=100 * 1024**3,
        memory_pressure_critical=False,
        pressure_reason="ok",
    )
    app = create_gateway_app(cfg, resource_probe_fn=lambda: ok_snap)
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        body = h.json()
        assert body["status"] == "ok"
        assert body["model_present"] is False
        assert "gw-secret-token" not in json.dumps(body)

        r = client.get("/ready")
        assert r.status_code == 503

        unauth_models = client.get("/v1/models")
        assert unauth_models.status_code == 401

        unauth = client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
        assert unauth.status_code == 401

        wrong = client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer wrong-token"},
            json={"messages": [{"role": "user", "content": "hi"}]},
        )
        assert wrong.status_code == 401


def test_gateway_completions_and_generate_mocked(tmp_path):
    cfg = _make_test_config(tmp_path, model_exists=True)
    ok_snap = ResourceSnapshot(
        host_total_memory_bytes=64 * 1024**3,
        host_available_memory_bytes=32 * 1024**3,
        host_free_memory_bytes=10 * 1024**3,
        swap_total_bytes=4 * 1024**3,
        swap_free_bytes=3 * 1024**3,
        swap_used_bytes=1 * 1024**3,
        swap_used_ratio=0.25,
        cgroup_version="v2",
        cgroup_memory_limit_bytes=None,
        cgroup_memory_usage_bytes=None,
        effective_memory_limit_bytes=64 * 1024**3,
        effective_available_memory_bytes=32 * 1024**3,
        host_logical_cpus=4,
        cgroup_cpu_quota_cores=None,
        effective_cpu_cores=4.0,
        process_rss_bytes=100 * 1024**2,
        psi_memory_some_avg10=0.0,
        psi_memory_full_avg10=0.0,
        disk_total_bytes=200 * 1024**3,
        disk_free_bytes=100 * 1024**3,
        memory_pressure_critical=False,
        pressure_reason="ok",
    )
    app = create_gateway_app(cfg, resource_probe_fn=lambda: ok_snap)

    with TestClient(app) as client:
        mock_http = MagicMock()
        async def _fake_post(url, json=None):
            res = MagicMock()
            res.status_code = 200
            res.json.return_value = {
                "choices": [{"message": {"role": "assistant", "content": "Mocked GGUF reply."}}]
            }
            return res

        app.state.http_client.post = _fake_post

        r1 = client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer gw-secret-token"},
            json={"messages": [{"role": "user", "content": "Hello"}]},
        )
        assert r1.status_code == 200
        assert r1.json()["choices"][0]["message"]["content"] == "Mocked GGUF reply."

        r2 = client.post(
            "/generate",
            headers={"Authorization": "Bearer gw-secret-token"},
            json={"query": "Hello"},
        )
        assert r2.status_code == 200
        assert r2.json()["response"] == "Mocked GGUF reply."

        r3 = client.get(
            "/v1/models",
            headers={"Authorization": "Bearer gw-secret-token"},
        )
        assert r3.status_code == 200
        m_body = r3.json()
        assert m_body["object"] == "list"
        assert m_body["data"][0]["id"] == "uniguru-qwen2.5-7b-edu"
        assert m_body["data"][0]["backend"] == "llama.cpp"


def test_bounded_scheduler_concurrency_overflow_and_timeout():
    async def _run():
        sched = BoundedInferenceScheduler(max_concurrent=2, queue_capacity=1, queue_wait_timeout=0.05)
        await sched.acquire()
        await sched.acquire()
        assert sched.active_generations == 2

        # Third request enters queue (capacity=1) and times out -> HTTP 503
        with pytest.raises(Exception) as exc_timeout:
            await sched.acquire()
        assert exc_timeout.value.status_code == 503

        # Hold queue slot while another arrives -> HTTP 429 overflow
        waiter = asyncio.create_task(sched.acquire())
        await asyncio.sleep(0.01)
        with pytest.raises(Exception) as exc_overflow:
            await sched.acquire()
        assert exc_overflow.value.status_code == 429

        await sched.release()
        await waiter
        await sched.release()
        await sched.release()

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 3. Conversion Tooling Safeguards (No execution)
# ---------------------------------------------------------------------------

def test_prepare_qwen_gguf_safeguards_and_dry_run(tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "adapter_config.json").write_text(
        json.dumps({"peft_type": "LORA", "base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct", "r": 16, "lora_alpha": 16}),
        encoding="utf-8",
    )
    (adapter / "adapter_model.safetensors").write_bytes(b"STUB")
    (adapter / "tokenizer_config.json").write_text(json.dumps({"tokenizer_class": "Qwen2Tokenizer"}), encoding="utf-8")

    with pytest.raises(ValueError):
        check_output_safeguard(adapter, adapter / "sub")
    with pytest.raises(ValueError):
        check_output_safeguard(adapter, tmp_path / "checkpoints" / "out")

    plan = build_conversion_plan(
        adapter_dir=adapter,
        base_model="Qwen/Qwen2.5-7B-Instruct",
        output_dir=tmp_path / "exported",
        quantization="Q4_K_M",
        llama_cpp_dir=tmp_path / "llama.cpp",
    )
    assert plan["quantization"] == "Q4_K_M"
    assert len(plan["commands"]) == 3


def test_gateway_timeout_budget_aligned_within_backend_read_timeout(monkeypatch):
    monkeypatch.delenv("INFERENCE_GENERATION_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("INFERENCE_QUEUE_WAIT_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("INFERENCE_CONNECT_TIMEOUT_SECONDS", raising=False)
    cfg = CpuInferenceConfig.from_env()
    assert cfg.generation_timeout_seconds == 145.0
    assert cfg.queue_wait_timeout_seconds == 25.0
    assert cfg.connect_timeout_seconds == 3.0
    assert cfg.queue_wait_timeout_seconds + cfg.connect_timeout_seconds + cfg.generation_timeout_seconds <= 180.0


def test_gateway_timeout_and_upstream_error_classifications(tmp_path, caplog):
    import logging
    import httpx

    cfg = _make_test_config(tmp_path)
    ok_snap = ResourceSnapshot(
        host_total_memory_bytes=64 * 1024**3,
        host_available_memory_bytes=32 * 1024**3,
        host_free_memory_bytes=10 * 1024**3,
        swap_total_bytes=4 * 1024**3,
        swap_free_bytes=3 * 1024**3,
        swap_used_bytes=1 * 1024**3,
        swap_used_ratio=0.25,
        cgroup_version="v2",
        cgroup_memory_limit_bytes=None,
        cgroup_memory_usage_bytes=None,
        effective_memory_limit_bytes=64 * 1024**3,
        effective_available_memory_bytes=32 * 1024**3,
        host_logical_cpus=4,
        cgroup_cpu_quota_cores=None,
        effective_cpu_cores=4.0,
        process_rss_bytes=100 * 1024**2,
        psi_memory_some_avg10=0.0,
        psi_memory_full_avg10=0.0,
        disk_total_bytes=200 * 1024**3,
        disk_free_bytes=100 * 1024**3,
        memory_pressure_critical=False,
        pressure_reason="ok",
    )
    app = create_gateway_app(config=cfg, resource_probe_fn=lambda: ok_snap)
    headers = {"Authorization": "Bearer gw-secret-token"}
    payload = {"messages": [{"role": "user", "content": "What is the capital of Japan?"}], "max_tokens": 32}

    with TestClient(app) as client:
        # 1. Generation timeout -> HTTP 504 + timing log
        async def _raise_read_timeout(*_args, **_kwargs):
            raise httpx.ReadTimeout("upstream read timed out")

        app.state.http_client.post = _raise_read_timeout  # type: ignore[method-assign]
        with caplog.at_level(logging.WARNING, logger="uniguru.inference.cpu_gateway"):
            r504 = client.post("/v1/chat/completions", json=payload, headers=headers)
        assert r504.status_code == 504
        assert "timeout_category=generation_timeout" in caplog.text
        assert "gw-secret-token" not in caplog.text

        # 2. Upstream connection failure -> HTTP 502
        async def _raise_connect_error(*_args, **_kwargs):
            raise httpx.ConnectError("connection refused")

        app.state.http_client.post = _raise_connect_error  # type: ignore[method-assign]
        r502 = client.post("/v1/chat/completions", json=payload, headers=headers)
        assert r502.status_code == 502
        assert "timeout_category=upstream_connection_error" in caplog.text

        # 3. Upstream HTTP 500 -> HTTP 502
        async def _return_500(*_args, **_kwargs):
            return httpx.Response(500, json={"error": "boom"})

        app.state.http_client.post = _return_500  # type: ignore[method-assign]
        r502_http = client.post("/v1/chat/completions", json=payload, headers=headers)
        assert r502_http.status_code == 502
        assert "timeout_category=upstream_http_error" in caplog.text

        # 4. Queue wait timeout -> HTTP 503
        async def _run_queue_timeout():
            sched = app.state.scheduler
            await sched.acquire()
            try:
                with pytest.raises(Exception) as exc_q:
                    await sched.acquire()
                assert exc_q.value.status_code == 503
            finally:
                await sched.release()

        asyncio.run(_run_queue_timeout())


def test_gateway_enforces_absolute_total_deadline_and_releases_slot(tmp_path):
    from dataclasses import replace

    base_cfg = _make_test_config(tmp_path)
    tight_cfg = replace(
        base_cfg,
        queue_wait_timeout_seconds=0.05,
        connect_timeout_seconds=0.05,
        generation_timeout_seconds=0.08,
    )
    ok_snap = ResourceSnapshot(
        host_total_memory_bytes=64 * 1024**3,
        host_available_memory_bytes=32 * 1024**3,
        host_free_memory_bytes=10 * 1024**3,
        swap_total_bytes=4 * 1024**3,
        swap_free_bytes=3 * 1024**3,
        swap_used_bytes=1 * 1024**3,
        swap_used_ratio=0.25,
        cgroup_version="v2",
        cgroup_memory_limit_bytes=None,
        cgroup_memory_usage_bytes=None,
        effective_memory_limit_bytes=64 * 1024**3,
        effective_available_memory_bytes=32 * 1024**3,
        host_logical_cpus=4,
        cgroup_cpu_quota_cores=None,
        effective_cpu_cores=4.0,
        process_rss_bytes=100 * 1024**2,
        psi_memory_some_avg10=0.0,
        psi_memory_full_avg10=0.0,
        disk_total_bytes=200 * 1024**3,
        disk_free_bytes=100 * 1024**3,
        memory_pressure_critical=False,
        pressure_reason="ok",
    )
    app = create_gateway_app(config=tight_cfg, resource_probe_fn=lambda: ok_snap)
    headers = {"Authorization": "Bearer gw-secret-token"}

    with TestClient(app) as client:
        # 1. Non-streaming slow call hits absolute deadline -> 504 and releases slot
        async def _slow_post(*_args, **_kwargs):
            await asyncio.sleep(0.35)
            return None

        app.state.http_client.post = _slow_post  # type: ignore[method-assign]
        r504 = client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "hi"}], "max_tokens": 16},
            headers=headers,
        )
        assert r504.status_code == 504
        assert app.state.scheduler.active_generations == 0

        # 2. Streaming slow repeated chunks exceed absolute deadline -> stream timeout error & releases slot
        class _SlowStreamCtx:
            status_code = 200

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_exc):
                return False

            async def aiter_lines(self):
                for idx in range(6):
                    await asyncio.sleep(0.06)
                    yield f'data: {{"choices": [{{"delta": {{"content": "tok{idx}"}}}}]}}'

        app.state.http_client.stream = lambda *_a, **_kw: _SlowStreamCtx()  # type: ignore[method-assign]
        r_stream = client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "hi"}], "max_tokens": 16, "stream": True},
            headers=headers,
        )
        assert r_stream.status_code == 200
        assert "Inference generation timed out" in r_stream.text
        assert app.state.scheduler.active_generations == 0
