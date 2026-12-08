"""
Shared LLM endpoint, model, API-key, and timeout resolution for UniGuru.

Ensures production deployments with INFERENCE_GATEWAY_API_KEY (or
UNIGURU_ENVIRONMENT=production) route to the internal Qwen inference gateway
even if legacy Ollama defaults (localhost:11434 /api/generate, llama2/llama3)
remain in the environment, while preserving local development behavior.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

logger = logging.getLogger("uniguru.llm_config")

DEFAULT_GATEWAY_CHAT_URL = "http://uniguru-inference-gateway:8001/v1/chat/completions"
DEFAULT_GATEWAY_MODEL = "uniguru-qwen2.5-7b-edu"

_OBSOLETE_OLLAMA_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0"})
_OBSOLETE_MODELS = frozenset({"llama2", "llama3", "demo-safety-llm"})


@dataclass(frozen=True)
class ResolvedLLMConfig:
    url: str
    model: str
    api_key: str
    timeout_seconds: float
    connect_timeout_seconds: float
    using_gateway: bool
    obsolete_url_overridden: bool = False
    obsolete_model_overridden: bool = False
    missing_gateway_credentials: bool = False


def is_obsolete_ollama_url(url: str) -> bool:
    """Return True if url points to a legacy local Ollama /api/generate endpoint."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower().rstrip("/")
    if path == "/api/generate" and host in _OBSOLETE_OLLAMA_HOSTS:
        return True
    if parsed.port == 11434 and host in _OBSOLETE_OLLAMA_HOSTS:
        return True
    return False


def is_loopback_qwen_url(url: str) -> bool:
    """Return True for local Qwen endpoints that resolve to the API container in production."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower().rstrip("/")
    return (
        host in _OBSOLETE_OLLAMA_HOSTS
        and parsed.port == 8001
        and path in {"/generate", "/api/generate", "/chat/completions", "/v1/chat/completions"}
    )


def _is_gateway_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    return "uniguru-inference-gateway" in host or parsed.port == 8001


def resolve_llm_api_key(
    explicit_api_key: Optional[str] = None,
    *,
    using_gateway: bool = False,
) -> str:
    """
    Resolve API key safely.
    - When targeting the inference gateway: INFERENCE_GATEWAY_API_KEY > UNIGURU_LLM_API_KEY > ''.
    - For legacy non-gateway endpoints: UNIGURU_LLM_API_KEY > INFERENCE_GATEWAY_API_KEY > ''.
    """
    explicit = (explicit_api_key or "").strip()
    if explicit:
        return explicit
    gateway_key = os.getenv("INFERENCE_GATEWAY_API_KEY", "").strip()
    legacy_key = os.getenv("UNIGURU_LLM_API_KEY", "").strip()
    if using_gateway:
        return gateway_key or legacy_key or ""
    return legacy_key or gateway_key or ""


def resolve_llm_endpoint_config(
    *,
    explicit_url: Optional[str] = None,
    explicit_model: Optional[str] = None,
    explicit_api_key: Optional[str] = None,
    default_url: str = "internal://demo-llm",
    default_model: str = DEFAULT_GATEWAY_MODEL,
    default_timeout_seconds: float = 60.0,
) -> ResolvedLLMConfig:
    """
    Resolve LLM URL, model, Bearer API key, and timeout safely.

    When INFERENCE_GATEWAY_API_KEY is present or UNIGURU_ENVIRONMENT=production,
    obsolete local Ollama URLs, loopback Qwen URLs, and llama2/llama3 model names
    are overridden to the internal inference gateway and Qwen model.
    In local development (no gateway key and non-production env), explicit
    localhost Ollama URLs continue to work as configured.
    """
    gateway_key_present = bool(os.getenv("INFERENCE_GATEWAY_API_KEY", "").strip())
    is_production = os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production"
    prefer_gateway = gateway_key_present or is_production

    gateway_url = os.getenv("UNIGURU_INFERENCE_GATEWAY_URL", "").strip() or DEFAULT_GATEWAY_CHAT_URL
    raw_url = (
        (explicit_url or "").strip()
        or os.getenv("UNIGURU_LLM_URL", "").strip()
        or os.getenv("LOCAL_LLM_URL", "").strip()
        or os.getenv("LLM_ENDPOINT", "").strip()
    )

    obsolete_url_overridden = False
    if prefer_gateway and (
        not raw_url
        or is_obsolete_ollama_url(raw_url)
        or is_loopback_qwen_url(raw_url)
    ):
        if raw_url:
            logger.warning(
                "Local-only LLM URL detected in gateway/production environment; routing to %s",
                gateway_url,
            )
            obsolete_url_overridden = True
        resolved_url = gateway_url
    elif raw_url:
        resolved_url = raw_url
    else:
        resolved_url = default_url

    raw_model = (explicit_model or "").strip() or os.getenv("UNIGURU_LLM_MODEL", "").strip()
    obsolete_model_overridden = False
    using_gateway = _is_gateway_url(resolved_url)
    api_key = resolve_llm_api_key(explicit_api_key, using_gateway=using_gateway)
    if (prefer_gateway or using_gateway) and (not raw_model or raw_model.lower() in _OBSOLETE_MODELS):
        if raw_model:
            logger.warning(
                "Obsolete LLM model %r overridden to %r for inference gateway.",
                raw_model,
                DEFAULT_GATEWAY_MODEL,
            )
            obsolete_model_overridden = True
        resolved_model = DEFAULT_GATEWAY_MODEL
    else:
        resolved_model = raw_model or default_model

    raw_timeout = (
        os.getenv("UNIGURU_LLM_TIMEOUT_SECONDS", "").strip()
        or os.getenv("UNIGURU_LLM_READ_TIMEOUT", "").strip()
    )
    effective_default_timeout = 180.0 if using_gateway else default_timeout_seconds
    timeout_seconds = effective_default_timeout
    if raw_timeout:
        try:
            timeout_seconds = max(1.0, min(300.0, float(raw_timeout)))
        except ValueError:
            timeout_seconds = effective_default_timeout

    raw_connect_timeout = os.getenv("UNIGURU_LLM_CONNECT_TIMEOUT", "").strip()
    connect_timeout_seconds = 3.0
    if raw_connect_timeout:
        try:
            connect_timeout_seconds = max(0.5, min(30.0, float(raw_connect_timeout)))
        except ValueError:
            connect_timeout_seconds = 3.0

    missing_gateway_credentials = using_gateway and not api_key
    if missing_gateway_credentials:
        logger.error(
            "Inference gateway URL is configured (%s) without UNIGURU_LLM_API_KEY or INFERENCE_GATEWAY_API_KEY.",
            resolved_url,
        )

    return ResolvedLLMConfig(
        url=resolved_url,
        model=resolved_model,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        connect_timeout_seconds=connect_timeout_seconds,
        using_gateway=using_gateway,
        obsolete_url_overridden=obsolete_url_overridden,
        obsolete_model_overridden=obsolete_model_overridden,
        missing_gateway_credentials=missing_gateway_credentials,
    )
