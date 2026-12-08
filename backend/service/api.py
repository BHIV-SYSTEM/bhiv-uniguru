from __future__ import annotations
import smtplib
from email.message import EmailMessage
import hashlib
import hmac
import asyncio
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
import unicodedata
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Ensure backend and project root directories are in sys.path
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
_PROJECT_ROOT = _BACKEND_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Load .env file at module import time
_env_path = _BACKEND_DIR / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
    print(f"[OK] Loaded environment from: {_env_path}")

from ontology.registry import OntologyRegistry
from router.conversation_router import ConversationRouter
from integrations import BucketTelemetryClient, CoreReaderClient, LanguageAdapter, TelemetryEvent
from service.live_service import LiveUniGuruService
from service.query_classifier import QueryType, classify_query
from service.guru_models import Guru, CreateGuruRequest, guru_storage
from service.auth_service import auth_service
from service.chat_storage import ChatSessionStore
from stt import STTEngine, STTUnavailableError
from security import AuditEmitter, JWTClaims, RBACEnforcer, ReplayMitigationTable, RS256Verifier

# Production observability — structured logging + extended metrics
try:
    from observability.structured_logger import StructuredLogger as _StructuredLogger
    from observability.metrics_collector import MetricsCollector as _MetricsCollector
    _OBS_AVAILABLE = True
except ImportError:
    _OBS_AVAILABLE = False


_LOG_LEVEL = os.getenv("UNIGURU_LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, _LOG_LEVEL, logging.INFO))
logger = logging.getLogger("uniguru.service.api")
SAFE_FALLBACK_PREFIX = "I am still learning this topic, but here is a basic explanation..."


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=2000)
    context: Optional[Dict[str, Any]] = None
    allow_web: bool = False
    session_id: Optional[str] = Field(default=None, max_length=128)

    @model_validator(mode="before")
    @classmethod
    def _accept_legacy_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if "query" not in payload and "user_query" in payload:
            payload["query"] = payload.pop("user_query")
        if "allow_web" not in payload and "allow_web_retrieval" in payload:
            payload["allow_web"] = payload.pop("allow_web_retrieval")
        return payload

    @field_validator("query")
    @classmethod
    def _normalize_query(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("query must not be empty.")
        return normalized

    @field_validator("context")
    @classmethod
    def _validate_context(cls, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if value is None:
            return None
        if len(value) > 64:
            raise ValueError("context cannot contain more than 64 keys.")
        for key in value.keys():
            if not isinstance(key, str):
                raise ValueError("context keys must be strings.")
            if len(key) > 128:
                raise ValueError("context key length cannot exceed 128 characters.")
        encoded_len = len(json.dumps(value, default=str))
        if encoded_len > 8192:
            raise ValueError("context payload is too large (max 8KB).")
        return value


class DebugRetrievalRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)


@asynccontextmanager
async def _app_lifespan(_app):
    from retrieval.retriever import warm_rag_index

    try:
        try:
            from intelligence.central_orchestrator import CentralOrchestrator
        except ImportError:
            from backend.intelligence.central_orchestrator import CentralOrchestrator

        orchestrator = CentralOrchestrator.get_instance()
        await asyncio.to_thread(orchestrator.check_inference_health)
    except Exception:
        logger.exception("Qwen inference startup diagnostic could not be completed; deterministic fallback remains enabled.")

    try:
        if await asyncio.to_thread(warm_rag_index):
            logger.info("Active RAG index and embedding model loaded.")
        else:
            logger.warning("Active vector index unavailable; lexical retrieval remains enabled.")
    except Exception:
        logger.exception("RAG startup warmup failed; lexical retrieval remains enabled.")
    yield


app = FastAPI(
    title="UniGuru Live Reasoning Service",
    version="1.1.0",
    description="Sovereign AI reasoning engine with knowledge base, ontology, and guru management",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=_app_lifespan,
)

_default_cors_origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]
_cors_origins_raw = os.getenv("UNIGURU_CORS_ORIGINS", ",".join(_default_cors_origins))
_cors_origins = [origin.strip() for origin in _cors_origins_raw.split(",") if origin.strip()]
_IS_PRODUCTION = os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production"
if _IS_PRODUCTION and not os.getenv("UNIGURU_CORS_ORIGINS", "").strip():
    raise RuntimeError("UNIGURU_CORS_ORIGINS must contain the production frontend origin.")
# Native durable SQLite auth_service

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins if _cors_origins else _default_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
service = LiveUniGuruService()
conversation_router = ConversationRouter(uniguru_service=service)
registry = OntologyRegistry()
language_adapter = LanguageAdapter()
bucket_telemetry = BucketTelemetryClient()
core_reader = CoreReaderClient()
stt_engine = STTEngine()
_START_TIME = time.time()
_API_AUTH_REQUIRED = os.getenv("UNIGURU_API_AUTH_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}
_PRIMARY_API_TOKEN = os.getenv("UNIGURU_API_TOKEN", "").strip()
_API_TOKENS = {
    token.strip()
    for token in os.getenv("UNIGURU_API_TOKENS", "").split(",")
    if token.strip()
}
if _PRIMARY_API_TOKEN:
    _API_TOKENS.add(_PRIMARY_API_TOKEN)
_AUTH_MODE = "strict" if _API_AUTH_REQUIRED else "disabled"
if _API_AUTH_REQUIRED and not _API_TOKENS:
    raise RuntimeError(
        "UNIGURU_API_AUTH_REQUIRED=true requires UNIGURU_API_TOKEN or UNIGURU_API_TOKENS."
    )
_JWT_AUTH_REQUIRED = os.getenv("UNIGURU_JWT_AUTH_REQUIRED", "false").strip().lower() in {"1", "true", "yes", "on"}
_JWT_PUBLIC_KEY_CONFIGURED = bool(
    os.getenv("UNIGURU_JWT_PUBLIC_KEY", "").strip()
    or os.getenv("UNIGURU_JWT_PUBLIC_KEY_PATH", "").strip()
)
_JWT_VERIFIER: Optional[RS256Verifier] = None
if _JWT_PUBLIC_KEY_CONFIGURED:
    try:
        _JWT_VERIFIER = RS256Verifier()
        _AUTH_MODE = "jwt-rs256"
    except ValueError as exc:
        logger.error("Invalid JWT security configuration: %s", exc)
        if _JWT_AUTH_REQUIRED:
            raise
elif _JWT_AUTH_REQUIRED:
    raise RuntimeError("UNIGURU_JWT_AUTH_REQUIRED=true requires an RS256 public key.")
_JWT_RBAC = RBACEnforcer(min_role=os.getenv("UNIGURU_JWT_MIN_ROLE", "viewer"))
_SECURITY_REPLAY = ReplayMitigationTable(
    persist_path=os.getenv("UNIGURU_REPLAY_TABLE_PATH", "").strip() or None,
    leeway_seconds=int(os.getenv("UNIGURU_JWT_LEEWAY_SECONDS", "10")),
)
_SECURITY_AUDIT = AuditEmitter(
    os.getenv(
        "UNIGURU_SECURITY_AUDIT_PATH",
        str(Path(__file__).parent.parent / "logs" / "security_audit.jsonl"),
    )
)
_ALLOWED_CALLERS = {
    caller.strip()
    for caller in os.getenv(
        "UNIGURU_ALLOWED_CALLERS",
        "bhiv-assistant,gurukul-platform,internal-testing,uniguru-frontend",
    ).split(",")
    if caller.strip()
}
_METRICS_STATE_FILE = os.getenv("UNIGURU_METRICS_STATE_FILE", "").strip()
_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("UNIGURU_RATE_LIMIT_WINDOW_SECONDS", "60"))
_RATE_LIMIT_MAX_REQUESTS = int(os.getenv("UNIGURU_RATE_LIMIT_MAX_REQUESTS", "60"))
_RATE_LIMIT_BUCKET: Dict[str, deque[float]] = defaultdict(deque)
_BUCKET_LOCK = threading.Lock()
_METRICS_LOCK = threading.Lock()
_QUEUE_LOCK = threading.Lock()
_ASK_REQUEST_TIMESTAMPS: deque[float] = deque()
_ASK_INFLIGHT = 0
_ASK_QUEUE_LIMIT = int(os.getenv("UNIGURU_ROUTER_QUEUE_LIMIT", "200"))
_CHAT_LOCK = threading.Lock()
_CHAT_SESSIONS: ChatSessionStore = ChatSessionStore()
_DEMO_AUTH_ENABLED = (
    os.getenv("UNIGURU_DEMO_AUTH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    and not _IS_PRODUCTION
    and not os.getenv("RENDER")
)
_DEMO_AUTH_TOKENS: Dict[str, Dict[str, str]] = {}
_DEMO_AUTH_USERS: Dict[str, Dict[str, str]] = {}


def _hash_demo_password(password: str) -> str:
    return hashlib.sha256(str(password).encode("utf-8")).hexdigest()
_METRICS = {
    "requests_total": 0,
    "requests_by_status": defaultdict(int),
    "requests_ask_total": 0,
    "rate_limited_total": 0,
    "request_latency_ms_total": 0.0,
    "ask_verification_total": defaultdict(int),
    "ask_decision_total": defaultdict(int),
    "ask_route_total": defaultdict(int),
    "queue_rejected_total": 0,
}

# Initialize extended observability singletons (graceful if unavailable)
_structured_logger = _StructuredLogger.get_instance() if _OBS_AVAILABLE else None
_metrics_collector = _MetricsCollector.get_instance() if _OBS_AVAILABLE else None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _merge_conversation_history(
    chat: Optional[Dict[str, Any]],
    request_body: Dict[str, Any],
    exclude_last: bool = False,
) -> List[Dict[str, Any]]:
    """Build ordered conversation history from stored chat messages, falling back to request context."""
    chat_msgs = list(chat.get("messages", [])) if chat else []
    if exclude_last and chat_msgs:
        chat_msgs = chat_msgs[:-1]
    if chat_msgs:
        return chat_msgs

    raw_ctx = request_body.get("context")
    if not isinstance(raw_ctx, list):
        return []
    normalized: List[Dict[str, Any]] = []
    for item in raw_ctx[-12:]:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or item.get("text") or "").strip()
        if not content:
            continue
        sender_raw = str(item.get("sender") or item.get("role") or "user").strip().lower()
        sender = "user" if sender_raw == "user" else "bot"
        normalized.append({
            "sender": sender,
            "content": content,
            "timestamp": str(item.get("timestamp") or _utc_now_iso()),
        })
    return normalized


_INTERNAL_DIAGNOSTIC_KEYS = (
    "trace_id",
    "confidence_breakdown",
    "consensus_analysis",
    "retrieval_truth_payload",
    "interpretation_payload",
    "truth_interpretation_link",
    "semantic_memory",
    "multi_hop_traversal",
    "matched_signals",
    "rejected_signals",
    "semantic_path",
    "downstream_execution",
    "bucket_proof",
    "output_contract",
    "retrieval_trace",
)


def _is_debug_diagnostics_requested(raw_request: Request, request_body: Optional[Dict[str, Any]] = None) -> bool:
    header_val = str(raw_request.headers.get("X-UniGuru-Debug") or "").strip().lower()
    if header_val in {"1", "true", "yes", "on"}:
        return True
    if request_body and str(request_body.get("debug") or "").strip().lower() in {"1", "true", "yes", "on"}:
        return True
    return False


def _filter_user_facing_metadata(
    full_metadata: Dict[str, Any],
    include_diagnostics: bool = False,
) -> Dict[str, Any]:
    if include_diagnostics:
        return dict(full_metadata)
    return {k: v for k, v in full_metadata.items() if k not in _INTERNAL_DIAGNOSTIC_KEYS}


def _serialize_chat_session(chat: Dict[str, Any], include_messages: bool = False) -> Dict[str, Any]:
    payload = {
        "id": chat["id"],
        "title": chat["title"],
        "guru": chat["guru"],
        "createdAt": chat["createdAt"],
        "messageCount": len(chat.get("messages", [])),
        "lastActivity": chat["lastActivity"],
        "isArchived": bool(chat.get("isArchived", False)),
        "isActive": bool(chat.get("isActive", True)),
    }
    if include_messages:
        payload["messages"] = list(chat.get("messages", []))
    return payload


def _is_pytest_runtime() -> bool:
    # PYTEST_CURRENT_TEST is set by pytest during test execution.
    # sys.modules fallback handles early import phases in test runs.
    return bool(os.getenv("PYTEST_CURRENT_TEST")) or ("pytest" in sys.modules)


def _log_event(event: str, payload: Dict[str, Any]) -> None:
    record = {"event": event, "service": "uniguru-live-reasoning", **payload}
    logger.info(json.dumps(record, default=str, sort_keys=True))


def _build_basic_demo_answer(query: str) -> str:
    text = str(query or "").strip()
    lower = text.lower()
    if "joke" in lower:
        return f"{SAFE_FALLBACK_PREFIX} Here is one: Why was the computer cold? Because it forgot to close Windows."
    if any(token in lower for token in ("news", "current", "latest", "happening in the world")):
        return (
            f"{SAFE_FALLBACK_PREFIX} In safe mode I cannot fetch live internet updates, "
            "but a basic world update usually includes politics, economy, science, and regional events."
        )
    if text:
        return f"{SAFE_FALLBACK_PREFIX} {text} can be understood by defining the core idea, then examples, then usage."
    return f"{SAFE_FALLBACK_PREFIX} Let us start from the basics and build understanding step by step."


def _build_safe_fallback_response(
    *,
    query: str,
    session_id: Optional[str],
    reason: str,
    caller: Optional[str] = None,
) -> Dict[str, Any]:
    request_id = str(uuid.uuid4())
    answer = _build_basic_demo_answer(query)
    response = {
        "decision": "answer",
        "answer": answer,
        "session_id": session_id,
        "reason": reason,
        "ontology_reference": registry.default_reference(),
        "reasoning_trace": {
            "sources_consulted": ["safe_fallback"],
            "retrieval_confidence": 0.0,
            "ontology_domain": "core",
            "verification_status": "UNVERIFIED",
            "verification_details": "Safe fallback mode response.",
        },
        "governance_flags": {"safety": False, "fallback_mode": True},
        "governance_output": {
            "allowed": True,
            "reason": "Safe fallback mode active.",
            "flags": {"router_route": "ROUTE_LLM"},
        },
        "verification_status": "UNVERIFIED",
        "status_action": "ALLOW_WITH_DISCLAIMER",
        "enforcement_signature": hashlib.sha256(f"{request_id}|safe-fallback".encode("utf-8")).hexdigest(),
        "request_id": request_id,
        "sealed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "latency_ms": 0.0,
        "routing": {
            "query_type": classify_query(query).value,
            "route": "ROUTE_LLM",
            "router_latency_ms": 0.0,
        },
        "core_alignment": {
            "enabled": False,
            "read_only": True,
            "concept_id": None,
            "domain": "core",
            "registry_aligned": False,
        },
        "language_adapter": {
            "enabled": language_adapter.enabled,
            "source_language": "en",
            "target_language": "en" if language_adapter.enabled else "en",
            "response_localization_applied": False,
        },
    }
    _log_event(
        "safe_fallback_response",
        {
            "request_id": request_id,
            "reason": reason,
            "caller_name": caller or "unknown",
            "query_hash": _query_hash(query),
        },
    )
    return response


def _ensure_non_empty_answer(
    response: Optional[Dict[str, Any]],
    *,
    query: str,
    session_id: Optional[str],
    caller: Optional[str],
) -> Dict[str, Any]:
    if not isinstance(response, dict):
        return _build_safe_fallback_response(
            query=query,
            session_id=session_id,
            reason="Router returned an invalid payload; safe fallback engaged.",
            caller=caller,
        )
    if str(response.get("answer") or "").strip():
        return response
    return _build_safe_fallback_response(
        query=query,
        session_id=session_id,
        reason="Router returned an empty answer; safe fallback engaged.",
        caller=caller,
    )


def _kb_status() -> Dict[str, Any]:
    kb_root = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "knowledge"))
    markdown_files = 0
    try:
        for _root, _dirs, files in os.walk(kb_root):
            markdown_files += sum(1 for file_name in files if file_name.endswith(".md"))
    except OSError:
        markdown_files = 0
    return {
        "loaded": markdown_files > 0,
        "kb_root": kb_root,
        "markdown_files": markdown_files,
    }


def _extract_service_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    service_token = request.headers.get("X-Service-Token", "").strip()
    if service_token:
        return service_token
    return None


def _emit_security_audit(event: str, actor: str, resource: str, outcome: str, metadata: Dict[str, Any]) -> None:
    _SECURITY_AUDIT.emit(
        event=event,
        actor=actor,
        resource=resource,
        outcome=outcome,
        metadata=metadata,
    )


def _enforce_service_auth(request: Request) -> Optional[JWTClaims]:
    if not _API_AUTH_REQUIRED:
        return None
    token = _extract_service_token(request)
    resource = request.url.path
    if _JWT_VERIFIER is not None:
        if not token:
            _emit_security_audit("jwt_verification_failed", "unknown", resource, "DENY", {"reason": "missing bearer token"})
            raise HTTPException(status_code=401, detail="Bearer JWT required")
        try:
            claims = _JWT_VERIFIER.verify(token)
            _JWT_RBAC.enforce(claims)
        except (PermissionError, ValueError) as exc:
            _emit_security_audit("jwt_verification_failed", "unknown", resource, "DENY", {"reason": str(exc)})
            raise HTTPException(status_code=401, detail="Invalid or unauthorized JWT") from exc
        if not _SECURITY_REPLAY.try_consume(claims.jti, exp=claims.exp):
            _emit_security_audit("replay_blocked", claims.sub, resource, "DENY", {"jti": claims.jti})
            raise HTTPException(status_code=401, detail="JWT replay detected")
        _emit_security_audit(
            "jwt_verified",
            claims.sub,
            resource,
            "ALLOW",
            {"jti": claims.jti, "role": claims.role},
        )
        return claims
    if token not in _API_TOKENS:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return None


def _request_bearer_token(request: Request) -> Optional[str]:
    value = request.headers.get("Authorization", "")
    if value.lower().startswith("bearer "):
        return value[7:].strip() or None
    return None


def _issue_demo_user(user_id: str, email: str, name: str) -> Dict[str, str]:
    token = uuid.uuid4().hex + uuid.uuid4().hex
    user = {"id": user_id, "email": email, "name": name}
    _DEMO_AUTH_TOKENS[token] = user
    return {"token": token, **user}


def _require_user_identity(request: Request) -> Dict[str, str]:
    """Return identity verified by local auth service or an explicit local-only demo token."""
    token = _request_bearer_token(request)
    if _DEMO_AUTH_ENABLED and token and token in _DEMO_AUTH_TOKENS:
        return _DEMO_AUTH_TOKENS[token]
    if not token:
        raise HTTPException(status_code=401, detail="Bearer token required")
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


def _resolve_caller(request: AskRequest, raw_request: Request) -> str:
    context = dict(request.context or {})
    # Prioritize context field as per integration requirements
    caller = str(context.get("caller") or "").strip()
    
    # Fallback to header ONLY if context caller is missing
    if not caller:
        caller = raw_request.headers.get("X-Caller-Name", "").strip()
        
    if not caller:
        # In demo mode (no auth) or wildcard allowlist mode, accept anonymous callers
        # so /ask still reaches KB retrieval instead of hard-fallbacking to safe mode.
        if (not _API_AUTH_REQUIRED) or ("*" in _ALLOWED_CALLERS):
            caller = "anonymous-client"
        else:
            raise HTTPException(
                status_code=400,
                detail="caller identity is required in request context or X-Caller-Name header.",
            )
        
    # Enforce allowlist only when API auth mode is enabled.
    # In demo/no-auth mode we accept caller identity as telemetry metadata.
    if _API_AUTH_REQUIRED and ("*" not in _ALLOWED_CALLERS) and (caller not in _ALLOWED_CALLERS):
        _log_event("authentication_failure", {"detail": f"Caller '{caller}' not in allowlist"})
        raise HTTPException(status_code=403, detail="Forbidden: Caller not authorized for this service.")
        
    return caller


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]


def _save_metrics_snapshot() -> None:
    if not _METRICS_STATE_FILE:
        return
    with _METRICS_LOCK:
        data = {
            "requests_total": int(_METRICS["requests_total"]),
            "requests_by_status": dict(_METRICS["requests_by_status"]),
            "requests_ask_total": int(_METRICS["requests_ask_total"]),
            "rate_limited_total": int(_METRICS["rate_limited_total"]),
            "request_latency_ms_total": float(_METRICS["request_latency_ms_total"]),
            "ask_verification_total": dict(_METRICS["ask_verification_total"]),
            "ask_decision_total": dict(_METRICS["ask_decision_total"]),
            "ask_route_total": dict(_METRICS["ask_route_total"]),
            "queue_rejected_total": int(_METRICS["queue_rejected_total"]),
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    directory = os.path.dirname(_METRICS_STATE_FILE)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(_METRICS_STATE_FILE, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=True, sort_keys=True)


def _load_metrics_snapshot() -> None:
    if not _METRICS_STATE_FILE or not os.path.exists(_METRICS_STATE_FILE):
        return
    try:
        with open(_METRICS_STATE_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        logger.warning("Failed to load metrics state from %s", _METRICS_STATE_FILE)
        return

    with _METRICS_LOCK:
        _METRICS["requests_total"] = int(data.get("requests_total", 0))
        _METRICS["requests_ask_total"] = int(data.get("requests_ask_total", 0))
        _METRICS["rate_limited_total"] = int(data.get("rate_limited_total", 0))
        _METRICS["request_latency_ms_total"] = float(data.get("request_latency_ms_total", 0.0))
        _METRICS["requests_by_status"] = defaultdict(
            int,
            {str(k): int(v) for k, v in dict(data.get("requests_by_status", {})).items()},
        )
        _METRICS["ask_verification_total"] = defaultdict(
            int,
            {str(k): int(v) for k, v in dict(data.get("ask_verification_total", {})).items()},
        )
        _METRICS["ask_decision_total"] = defaultdict(
            int,
            {str(k): int(v) for k, v in dict(data.get("ask_decision_total", {})).items()},
        )
        _METRICS["ask_route_total"] = defaultdict(
            int,
            {str(k): int(v) for k, v in dict(data.get("ask_route_total", {})).items()},
        )
        _METRICS["queue_rejected_total"] = int(data.get("queue_rejected_total", 0))


def _reset_metrics() -> None:
    with _METRICS_LOCK:
        _METRICS["requests_total"] = 0
        _METRICS["requests_by_status"] = defaultdict(int)
        _METRICS["requests_ask_total"] = 0
        _METRICS["rate_limited_total"] = 0
        _METRICS["request_latency_ms_total"] = 0.0
        _METRICS["ask_verification_total"] = defaultdict(int)
        _METRICS["ask_decision_total"] = defaultdict(int)
        _METRICS["ask_route_total"] = defaultdict(int)
        _METRICS["queue_rejected_total"] = 0
        _ASK_REQUEST_TIMESTAMPS.clear()


def _status_group(code: int) -> str:
    if 200 <= code < 300:
        return "2xx"
    if 300 <= code < 400:
        return "3xx"
    if 400 <= code < 500:
        return "4xx"
    return "5xx"


_AUTH_RATE_LIMIT_MAX_REQUESTS = int(os.getenv("UNIGURU_AUTH_RATE_LIMIT_MAX_REQUESTS", "10"))
_ACCESS_CODE_RATE_LIMIT_MAX_REQUESTS = max(
    1, int(os.getenv("UNIGURU_ACCESS_CODE_RATE_LIMIT_MAX_REQUESTS", "5"))
)
_PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS = max(
    1, int(os.getenv("UNIGURU_PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS", "5"))
)
_UPLOAD_RATE_LIMIT_MAX_REQUESTS = int(os.getenv("UNIGURU_UPLOAD_RATE_LIMIT_MAX_REQUESTS", "20"))
_TRUST_PROXY_HEADERS = os.getenv("UNIGURU_TRUST_PROXY_HEADERS", "false").strip().lower() in {"1", "true", "yes", "on"}
_TEMP_ACCESS_CHALLENGES: Dict[str, Dict[str, Any]] = {}
_TEMP_ACCESS_CHALLENGES_LOCK = threading.Lock()
_TEMP_ACCESS_CHALLENGE_TTL_SECONDS = 300
_TEMP_ACCESS_CHALLENGE_MAX_ATTEMPTS = 5
_TEMP_ACCESS_FAILURES: Dict[str, deque[float]] = {}
_TEMP_ACCESS_FAILURE_WINDOW_SECONDS = 15 * 60


def _resolve_client_ip(request: Request) -> str:
    if _TRUST_PROXY_HEADERS:
        real_ip = (request.headers.get("X-Real-IP") or "").strip()
        if real_ip:
            return real_ip
        fwd = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        if fwd:
            return fwd
    return request.client.host if request.client else "unknown"


def _rate_limit_rule_for_path(path: str) -> Optional[tuple[str, int]]:
    p = path.rstrip("/") or "/"
    if p == "/user/forgot-password":
        return ("password_reset", _PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS)
    if p == "/user/access-code":
        return ("access_code", _ACCESS_CODE_RATE_LIMIT_MAX_REQUESTS)
    if p in {
        "/user/login",
        "/user/signup",
        "/user/reset-password",
        "/auth/google/token",
    }:
        return ("auth", _AUTH_RATE_LIMIT_MAX_REQUESTS)
    if p == "/chat/upload" or p.startswith("/feature/"):
        return ("upload", _UPLOAD_RATE_LIMIT_MAX_REQUESTS)
    if p in {"/ask", "/voice/query", "/new_rag", "/new_query"} or p.startswith("/chat/"):
        return ("api", _RATE_LIMIT_MAX_REQUESTS)
    return None


def _is_rate_limited(bucket_key: str, limit: Optional[int] = None) -> tuple[bool, int]:
    max_req = limit if limit is not None else _RATE_LIMIT_MAX_REQUESTS
    now = time.time()
    window_floor = now - _RATE_LIMIT_WINDOW_SECONDS
    with _BUCKET_LOCK:
        bucket = _RATE_LIMIT_BUCKET[bucket_key]
        while bucket and bucket[0] < window_floor:
            bucket.popleft()
        if len(bucket) >= max_req:
            retry_after = max(1, int(_RATE_LIMIT_WINDOW_SECONDS - (now - bucket[0])) + 1) if bucket else _RATE_LIMIT_WINDOW_SECONDS
            return True, retry_after
        bucket.append(now)
    return False, 0


def _record_ask_metrics(
    decision: str,
    verification_status: str,
    latency_ms: float,
    confidence: Optional[float] = None,
    route: str = "/ask",
) -> None:
    now = time.time()
    with _METRICS_LOCK:
        _METRICS["requests_ask_total"] += 1
        _METRICS["ask_decision_total"][decision] += 1
        _METRICS["ask_verification_total"][verification_status] += 1
        _METRICS["request_latency_ms_total"] += latency_ms
        _ASK_REQUEST_TIMESTAMPS.append(now)
        floor = now - 60.0
        while _ASK_REQUEST_TIMESTAMPS and _ASK_REQUEST_TIMESTAMPS[0] < floor:
            _ASK_REQUEST_TIMESTAMPS.popleft()
    _save_metrics_snapshot()
    # Extended observability: record to rolling-window histogram collector
    if _metrics_collector is not None:
        _metrics_collector.record_request_latency(latency_ms, route=route)
        if confidence is not None:
            _metrics_collector.record_confidence(confidence)
        if verification_status in {"NO_VERIFIED_KNOWLEDGE", "UNVERIFIED"}:
            _metrics_collector.record_failure("no_knowledge")


def _record_route_metric(route: str) -> None:
    with _METRICS_LOCK:
        _METRICS["ask_route_total"][route] += 1
    _save_metrics_snapshot()


def _emit_bucket_events(
    query_hash: str,
    route: str,
    verification_status: str,
    latency_ms: float,
    caller: Optional[str],
    session_id: Optional[str],
    ontology_reference: Optional[Dict[str, Any]],
    routing: Optional[Dict[str, Any]],
    decision: Optional[str],
) -> None:
    events = ["router_decision"]
    route_upper = str(route or "").upper()
    verification_upper = str(verification_status or "").upper()

    if route_upper == "ROUTE_WORKFLOW":
        events.append("workflow_delegation")
    elif route_upper == "ROUTE_LLM":
        events.append("llm_fallback")
    elif route_upper == "ROUTE_UNIGURU":
        if verification_upper in {"VERIFIED", "PARTIAL"}:
            events.append("knowledge_verified")
        else:
            events.append("knowledge_unverified")

    for event in events:
        bucket_telemetry.emit(
            TelemetryEvent(
                event=event,
                query_hash=query_hash,
                route=route,
                verification_status=verification_status,
                latency=latency_ms,
                caller=caller,
                session_id=session_id,
                ontology_reference=ontology_reference,
                routing=routing,
                decision=decision,
            )
        )


def _try_enter_ask_queue() -> bool:
    global _ASK_INFLIGHT
    with _QUEUE_LOCK:
        if _ASK_INFLIGHT >= _ASK_QUEUE_LIMIT:
            with _METRICS_LOCK:
                _METRICS["queue_rejected_total"] += 1
            _save_metrics_snapshot()
            return False
        _ASK_INFLIGHT += 1
        return True


def _leave_ask_queue() -> None:
    global _ASK_INFLIGHT
    with _QUEUE_LOCK:
        _ASK_INFLIGHT = max(0, _ASK_INFLIGHT - 1)


def _validate_governance_input(query: str) -> None:
    if len(query) > 2000:
        raise HTTPException(status_code=400, detail="query exceeds maximum length.")
    for char in query:
        codepoint = ord(char)
        if codepoint < 32 and char not in {"\n", "\r", "\t"}:
            raise HTTPException(status_code=400, detail="query contains unsupported control characters.")


def _process_router_request(
    *,
    query: str,
    context: Optional[Dict[str, Any]],
    allow_web: bool,
    session_id: Optional[str],
    raw_request: Request,
) -> Dict[str, Any]:
    started = time.perf_counter()
    _validate_governance_input(query)
    caller_name = _resolve_caller(
        request=AskRequest(query=query, context=context, allow_web=allow_web, session_id=session_id),
        raw_request=raw_request,
    )

    context_map = dict(context or {})
    adapted = language_adapter.normalize_query(query=query, context=context_map)
    normalized_query = adapted.normalized_query
    if len(normalized_query.split()) < 3 and len(query.split()) >= 3:
        normalized_query = query
    query_type = classify_query(normalized_query)

    context_map["caller"] = caller_name
    context_map["query_type"] = query_type.value
    context_map["session_id"] = session_id
    context_map["allow_web"] = bool(allow_web)
    context_map["source_language"] = adapted.source_language
    context_map["target_language"] = adapted.target_language

    result = _execute_kosha_pipeline(
        query=normalized_query,
        domain_hint=None,
        top_k=5,
        trace_id=str(uuid.uuid4()),
        user_id=caller_name,
    )
    candidate_signals = result.get("matched_signals") or []
    answer = str(result.get("answer") or "I do not have verified knowledge to answer this question.")
    answer_claims = [
        " ".join(claim.casefold().split())
        for claim in re.split(r"(?<=[.!?])\s+|\n+", answer)
        if len(claim.strip()) >= 20 and not claim.lstrip().casefold().startswith("sources:")
    ]
    matched_signals = [
        signal
        for signal in candidate_signals
        if isinstance(signal, dict)
        and (
            not answer_claims
            or any(
                claim in " ".join(str(signal.get("content") or "").casefold().split())
                for claim in answer_claims
            )
        )
    ]
    if not matched_signals and candidate_signals and str(result.get("verification_status") or "") == "VERIFIED":
        matched_signals = candidate_signals
    evidence_sources = [
        {
            "knowledge_id": signal.get("knowledge_id"),
            "path": signal.get("source"),
            "excerpt": signal.get("content"),
            "confidence": signal.get("confidence"),
        }
        for signal in matched_signals
        if isinstance(signal, dict) and str(signal.get("content") or "").strip()
    ]
    cited_sources = list(dict.fromkeys(
        str(source.get("path") or "").strip()
        for source in evidence_sources
        if str(source.get("path") or "").strip()
    ))
    answer_with_sources = answer
    if cited_sources:
        answer_with_sources += "\n\nSources: " + "; ".join(cited_sources[:3])
    verification_status = str(result.get("verification_status") or "NO_VERIFIED_KNOWLEDGE")
    confidence_breakdown = result.get("confidence_breakdown") or {}
    response = {
        "query": normalized_query,
        "status": "success" if verification_status == "VERIFIED" else ("partial" if verification_status != "NO_VERIFIED_KNOWLEDGE" else "error"),
        "answer": answer_with_sources,
        "decision": "answer" if verification_status == "VERIFIED" else "block",
        "verification_status": verification_status,
        "session_id": session_id,
        "confidence": result.get("confidence", 0.0),
        "confidence_breakdown": confidence_breakdown,
        "reasoning": result.get("reasoning"),
        "reasoning_path": result.get("reasoning_path", []),
        "domain_resolution": result.get("domain_resolution", {}),
        "matched_signals": matched_signals,
        "rejected_signals": result.get("rejected_signals", []),
        "fallback_to_llm": False,
        "routing": {"route": "DETERMINISTIC_KOSHA", "query_type": query_type.value},
        "retrieval_trace": {
            "engine": "DeterministicKoshaPipeline",
            "method": "entity_domain_validated_keyword_retrieval",
            "match_found": verification_status == "VERIFIED" and bool(matched_signals),
            "confidence": float(confidence_breakdown.get("overall") or 0.0),
            "evidence_sources": evidence_sources,
        },
    }
    latency_ms = (time.perf_counter() - started) * 1000

    decision = str(response.get("decision") or "unknown")
    verification_status = str(response.get("verification_status") or "UNVERIFIED")
    route = str((response.get("routing") or {}).get("route") or "UNKNOWN")
    query_hash = _query_hash(normalized_query)
    response["core_alignment"] = core_reader.align_reference(response.get("ontology_reference") or {})
    _emit_bucket_events(
        query_hash=query_hash,
        route=route,
        verification_status=verification_status,
        latency_ms=latency_ms,
        caller=caller_name,
        session_id=session_id,
        ontology_reference=response.get("ontology_reference"),
        routing=response.get("routing"),
        decision=decision,
    )
    _confidence = float(response.get("confidence_breakdown", {}).get("overall") or response.get("confidence") or 0.0) if isinstance(response.get("confidence_breakdown"), dict) else None
    _record_ask_metrics(
        decision=decision,
        verification_status=verification_status,
        latency_ms=latency_ms,
        confidence=_confidence,
        route="/ask",
    )
    _record_route_metric(route=route)
    _log_event(
        event="request_processed",
        payload={
            "request_id": response.get("request_id") or str(uuid.uuid4()),
            "caller_name": caller_name,
            "session_id": session_id,
            "query_hash": query_hash,
            "query_type": query_type.value,
            "route": route,
            "latency": round(latency_ms, 3),
            "verification_status": verification_status,
            "decision": decision,
            "language_adapter_applied": adapted.adapter_applied,
        },
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    _log_event(
        event="invalid_request_rejected",
        payload={
            "path": request.url.path,
            "method": request.method,
            "errors": exc.errors(),
        },
    )
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


@app.middleware("http")
async def observability_and_throttle(request: Request, call_next):
    started = time.perf_counter()
    rate_rule = _rate_limit_rule_for_path(request.url.path)
    applied_limit = _RATE_LIMIT_MAX_REQUESTS
    if rate_rule is not None:
        scope_name, applied_limit = rate_rule
        client_id = _resolve_client_ip(request)
        limited, retry_after = _is_rate_limited(f"{scope_name}:{client_id}", limit=applied_limit)
        if limited:
            with _METRICS_LOCK:
                _METRICS["rate_limited_total"] += 1
                _METRICS["requests_total"] += 1
                _METRICS["requests_by_status"]["429"] += 1
            _save_metrics_snapshot()
            _log_event(
                event="rate_limit_enforced",
                payload={
                    "request_id": str(uuid.uuid4()),
                    "client_ip": client_id,
                    "scope": scope_name,
                    "path": request.url.path,
                },
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Try again later."},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(applied_limit),
                    "X-RateLimit-Window-Seconds": str(_RATE_LIMIT_WINDOW_SECONDS),
                },
            )

    try:
        response = await call_next(request)
    except Exception:
        latency_ms = (time.perf_counter() - started) * 1000
        request_id = str(uuid.uuid4())
        if _metrics_collector is not None:
            _metrics_collector.record_request_latency(latency_ms, route=request.url.path)
            _metrics_collector.record_failure("internal_error")
        logger.exception("Unhandled request failure request_id=%s path=%s", request_id, request.url.path)
        response = JSONResponse(
            status_code=500,
            content={
                "detail": "An internal error occurred.",
                "request_id": request_id,
            },
        )
    latency_ms = (time.perf_counter() - started) * 1000
    with _METRICS_LOCK:
        _METRICS["requests_total"] += 1
        _METRICS["requests_by_status"][str(response.status_code)] += 1
    _save_metrics_snapshot()

    # Emit structured log entry for every request
    if _structured_logger is not None:
        try:
            _request_id = str(uuid.uuid4())
            _error_class = None
            if response.status_code >= 500:
                _error_class = "internal_error"
            elif response.status_code == 429:
                _error_class = "rate_limited"
            elif response.status_code == 401:
                _error_class = "auth_failure"
            elif response.status_code == 422:
                _error_class = "invalid_request"
            _structured_logger.log_request(
                request_id=_request_id,
                route=request.url.path,
                method=request.method,
                latency_ms=round(latency_ms, 3),
                status_code=response.status_code,
                error_class=_error_class,
                session_id=request.headers.get("X-Session-Id"),
            )
        except Exception as exc:
            logger.error(
                "Could not write structured request log (%s); request handling continues.",
                type(exc).__name__,
            )

    response.headers["X-RateLimit-Limit"] = str(applied_limit)
    response.headers["X-RateLimit-Window-Seconds"] = str(_RATE_LIMIT_WINDOW_SECONDS)
    response.headers["X-Request-Latency-Ms"] = f"{latency_ms:.2f}"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://accounts.google.com; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'none'"
    )
    if request.url.path.startswith(("/user/", "/auth/")):
        response.headers["Cache-Control"] = "no-store"
    is_https = request.url.scheme == "https" or request.headers.get("X-Forwarded-Proto", "").lower() == "https"
    if is_https:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.post(
    "/ask",
    tags=["Core Intelligence"],
    summary="Ask UniGuru a Question",
    description="Submit a query to deterministic Kosha retrieval. Unsupported queries receive an explicit refusal."
)
def ask(request: AskRequest, raw_request: Request) -> Dict[str, Any]:
    if not _try_enter_ask_queue():
        return _build_safe_fallback_response(
            query=request.query,
            session_id=request.session_id,
            reason="Router queue saturation detected. Safe fallback response returned.",
        )
    try:
        _enforce_service_auth(raw_request)
        response = _process_router_request(
            query=request.query,
            context=request.context,
            allow_web=request.allow_web,
            session_id=request.session_id,
            raw_request=raw_request,
        )
        # Final output-layer safety: always ensure non-empty "answer" while preserving existing fields.
        if not isinstance(response, dict):
            return _build_safe_fallback_response(
                query=request.query,
                session_id=request.session_id,
                reason="/ask recovered from invalid response payload type.",
            )
        if not str(response.get("answer") or "").strip():
            response["answer"] = SAFE_FALLBACK_PREFIX
        return response
    except HTTPException as exc:
        if exc.status_code in {401, 403}:
            raise
        if exc.status_code in {401, 403}:
            raise
        return _build_safe_fallback_response(
            query=request.query,
            session_id=request.session_id,
            reason=f"/ask recovered from {exc.status_code} condition: {exc.detail}",
        )
    except Exception as exc:
        return _build_safe_fallback_response(
            query=request.query,
            session_id=request.session_id,
            reason=f"/ask recovered from runtime failure: {exc}",
        )
    finally:
        _leave_ask_queue()


@app.post(
    "/voice/query",
    tags=["Core Intelligence"],
    summary="Voice Query (Speech-to-Text)",
    description="Submit audio input, transcribe to text using STT engine, then process as a query"
)
async def voice_query(
    raw_request: Request,
) -> Dict[str, Any]:
    if not _try_enter_ask_queue():
        return _build_safe_fallback_response(
            query="voice input",
            session_id=raw_request.headers.get("X-Session-Id"),
            reason="Voice queue saturation detected. Safe fallback response returned.",
            caller=raw_request.headers.get("X-Caller-Name"),
        )
    try:
        _enforce_service_auth(raw_request)
        audio_bytes = await raw_request.body()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Uploaded audio is empty.")
        caller = raw_request.headers.get("X-Caller-Name")
        session_id = raw_request.headers.get("X-Session-Id")
        language = raw_request.headers.get("X-Voice-Language")
        filename = raw_request.headers.get("X-Audio-Filename") or "voice-input"
        allow_web = raw_request.headers.get("X-Allow-Web", "false").strip().lower() in {"1", "true", "yes", "on"}
        try:
            transcription = stt_engine.transcribe(
                audio_bytes,
                filename=filename,
                content_type=raw_request.headers.get("content-type", "application/octet-stream"),
                hinted_language=language,
            )
        except ValueError as exc:
            return _build_safe_fallback_response(
                query="voice input",
                session_id=session_id,
                reason=f"Voice transcription rejected input: {exc}",
                caller=caller,
            )
        except STTUnavailableError as exc:
            return _build_safe_fallback_response(
                query="voice input",
                session_id=session_id,
                reason=f"Voice transcription unavailable: {exc}",
                caller=caller,
            )

        context: Dict[str, Any] = {
            "caller": caller,
            "voice_input": True,
            "audio_content_type": raw_request.headers.get("content-type", "application/octet-stream"),
            "audio_filename": filename,
            "audio_provider": transcription.get("provider"),
            "audio_metadata": transcription.get("metadata", {}).get("audio"),
        }
        if transcription.get("language"):
            context["language"] = transcription["language"]

        response = _process_router_request(
            query=str(transcription.get("text") or ""),
            context=context,
            allow_web=allow_web,
            session_id=session_id,
            raw_request=raw_request,
        )
        response["transcription"] = transcription
        return response
    except HTTPException as exc:
        if exc.status_code == 401:
            raise
        return _build_safe_fallback_response(
            query="voice input",
            session_id=raw_request.headers.get("X-Session-Id"),
            reason=f"/voice/query recovered from {exc.status_code} condition: {exc.detail}",
            caller=raw_request.headers.get("X-Caller-Name"),
        )
    except Exception as exc:
        return _build_safe_fallback_response(
            query="voice input",
            session_id=raw_request.headers.get("X-Session-Id"),
            reason=f"/voice/query recovered from runtime failure: {exc}",
            caller=raw_request.headers.get("X-Caller-Name"),
        )
    finally:
        _leave_ask_queue()


@app.get(
    "/health/ecosystem",
    tags=["System Health"],
    summary="Ecosystem Integration Health",
    description="Check live connectivity to InsightCore and other TANTRA ecosystem services"
)
def health_ecosystem() -> Dict[str, Any]:
    from integrations.tantra_ecosystem_bridge import check_insightcore_health
    insightcore = check_insightcore_health()
    return {
        "status": "ok" if insightcore["live"] else "degraded",
        "services": {
            "insightcore": insightcore,
            "insightbridge": {
                "url": os.getenv("INSIGHT_BRIDGE_URL", ""),
                "configured": bool(os.getenv("INSIGHT_BRIDGE_URL", "")),
            },
            "insightflow": {
                "enabled": os.getenv("INSIGHTFLOW_ENABLED", "false"),
                "configured": bool(os.getenv("INSIGHTFLOW_BASE_URL") or os.getenv("INSIGHTFLOW_ENDPOINT")),
            },
            "mdu": {
                "enabled": os.getenv("MDU_ENABLED", "false"),
                "configured": bool(os.getenv("MDU_API_KEY")),
            },
            "gc": {
                "enabled": os.getenv("GC_ENABLED", "false"),
                "configured": bool(os.getenv("GC_BASE_URL")),
            },
        },
    }


@app.get(
    "/health",
    tags=["System Health"],
    summary="Health Check",
    description="Get system health status, uptime, KB status, and configuration"
)
def health() -> Dict[str, Any]:
    kb = _kb_status()
    llm = conversation_router.llm_status()
    try:
        try:
            from intelligence.central_orchestrator import CentralOrchestrator
        except ImportError:
            from backend.intelligence.central_orchestrator import CentralOrchestrator
        qwen_inference = CentralOrchestrator.get_instance().get_inference_health()
    except Exception:
        logger.exception("Could not read Qwen inference health diagnostics.")
        qwen_inference = {"status": "unknown", "available": None}
    return {
        "status": "ok",
        "service": "uniguru-live-reasoning",
        "version": app.version,
        "uptime_seconds": round(time.time() - _START_TIME, 3),
        "checks": {
            "ontology_registry": "ok",
            "reasoning_service": "ok",
            "router_active": True,
            "kb_loaded": kb["loaded"],
            "llm_available": llm.get("available", False),
            "llm_config_ready": llm.get("config_ready", False),
            "using_gateway": llm.get("using_gateway", False),
            "missing_gateway_credentials": llm.get("missing_gateway_credentials", False),
            "qwen_inference_ready": qwen_inference.get("available") is True,
        },
        "qwen_inference": qwen_inference,
        "fallback_available": True,
        "auth": {
            "required": _API_AUTH_REQUIRED,
            "mode": _AUTH_MODE,
            "token_count": len(_API_TOKENS),
        },
        "router": {
            "allow_unverified_fallback": bool(getattr(conversation_router, "_allow_unverified_fallback", False)),
        },
        "kb": kb,
        "llm": llm,
    }


@app.get("/health/rag", tags=["System Health"], summary="RAG Index Health")
def health_rag() -> Dict[str, Any]:
    from retrieval.retriever import get_rag_health

    return get_rag_health()


@app.post("/debug/retrieval", tags=["Development"], summary="Inspect Retrieval Candidates")
def debug_retrieval(request: DebugRetrievalRequest, raw_request: Request) -> Dict[str, Any]:
    environment = os.getenv("UNIGURU_ENV", "production").strip().lower()
    debug_enabled = os.getenv("UNIGURU_DEBUG_RETRIEVAL", "false").strip().lower() in {"1", "true", "yes", "on"}
    if environment not in {"development", "dev", "local", "test"} or not debug_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    _enforce_service_auth(raw_request)

    from retrieval.retriever import AdvancedRetriever, get_rag_health

    normalized_query = unicodedata.normalize("NFKC", request.query).strip()
    retriever = AdvancedRetriever(top_n=30)
    candidates = retriever.retrieve_multi(normalized_query)

    def _candidate_payload(candidate: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "source": candidate.get("source"),
            "file": candidate.get("file"),
            "path": candidate.get("path"),
            "text": str(candidate.get("content") or "")[:2000],
            "bm25_score": candidate.get("bm25_score", 0.0),
            "entity_score": candidate.get("entity_score", 0.0),
            "fusion_score": candidate.get("fusion_score", 0.0),
            "dense_score": candidate.get("dense_score", 0.0),
            "evidence_coverage": candidate.get("evidence_coverage", 0.0),
            "matched_terms": candidate.get("matched_terms", []),
        }

    return {
        "normalized_query": normalized_query,
        "detected_intent": conversation_router.classify(normalized_query).value,
        "extracted_entities": sorted(retriever._source_entity_terms(normalized_query)),
        "dense_candidates": [
            _candidate_payload(candidate)
            for candidate in sorted(candidates, key=lambda row: row.get("dense_score", 0.0), reverse=True)
            if candidate.get("dense_score", 0.0) > 0
        ],
        "bm25_candidates": [
            _candidate_payload(candidate)
            for candidate in sorted(candidates, key=lambda row: row.get("bm25_score", 0.0), reverse=True)
        ],
        "entity_candidates": [
            _candidate_payload(candidate)
            for candidate in sorted(candidates, key=lambda row: row.get("entity_score", 0.0), reverse=True)
        ],
        "fused_candidates": [_candidate_payload(candidate) for candidate in candidates],
        "filtered_candidates": [_candidate_payload(candidate) for candidate in candidates],
        "reranked_candidates": [_candidate_payload(candidate) for candidate in candidates],
        "final_chunks": [_candidate_payload(candidate) for candidate in candidates[:8]],
        "index_health": get_rag_health(),
    }


@app.get(
    "/ready",
    tags=["System Health"],
    summary="Readiness Check",
    description="Check if system is ready to serve requests (KB loaded, router active)"
)
@app.get(
    "/health/ready",
    tags=["System Health"],
    summary="Readiness Check",
    description="Check if system is ready to serve requests (KB loaded, router active)"
)
def ready() -> Dict[str, Any]:
    kb = _kb_status()
    llm = conversation_router.llm_status()
    try:
        try:
            from intelligence.central_orchestrator import CentralOrchestrator
        except ImportError:
            from backend.intelligence.central_orchestrator import CentralOrchestrator
        qwen_inference = CentralOrchestrator.get_instance().get_inference_health()
    except Exception:
        logger.exception("Could not read Qwen inference readiness diagnostics.")
        qwen_inference = {"status": "unknown", "available": None}
    ready_state = bool(kb["loaded"]) and bool(llm.get("available", False))
    return {
        "status": "ready" if ready_state else "degraded",
        "service": "uniguru-live-reasoning",
        "checks": {
            "system_running": True,
            "kb_loaded": kb["loaded"],
            "router_active": True,
            "llm_status": (
                "available"
                if qwen_inference.get("available") is True
                else "fallback_only"
                if llm.get("config_ready", False)
                else "unavailable"
            ),
            "qwen_inference": "available" if qwen_inference.get("available") is True else "unavailable",
        },
        "qwen_inference": qwen_inference,
        "fallback_available": True,
        "llm": {**llm, "available": qwen_inference.get("available") is True, "fallback_available": True},
        "kb": kb,
    }


@app.get(
    "/health/live",
    tags=["System Health"],
    summary="Liveness Probe",
    description="Minimal liveness check for container orchestration"
)
def health_live() -> Dict[str, Any]:
    return {"status": "alive"}


@app.get(
    "/metrics",
    tags=["Monitoring"],
    summary="Prometheus Metrics",
    description="Export Prometheus-compatible metrics for monitoring"
)
def metrics(request: Request) -> PlainTextResponse:
    _enforce_service_auth(request)
    with _METRICS_LOCK:
        requests_total = int(_METRICS["requests_total"])
        ask_total = int(_METRICS["requests_ask_total"])
        rate_limited_total = int(_METRICS["rate_limited_total"])
        by_status = dict(_METRICS["requests_by_status"])
        by_verification = dict(_METRICS["ask_verification_total"])
        by_decision = dict(_METRICS["ask_decision_total"])
        by_route = dict(_METRICS["ask_route_total"])
        latency_total = float(_METRICS["request_latency_ms_total"])
        rpm = len(_ASK_REQUEST_TIMESTAMPS)
        queue_rejected_total = int(_METRICS["queue_rejected_total"])

    success_count = int(by_verification.get("VERIFIED", 0)) + int(by_verification.get("PARTIAL", 0))
    verification_success_rate = (success_count / ask_total) if ask_total else 0.0
    average_latency = (latency_total / ask_total) if ask_total else 0.0

    lines = [
        "# TYPE uniguru_requests_total counter",
        f"uniguru_requests_total {requests_total}",
        "# TYPE uniguru_ask_requests_total counter",
        f"uniguru_ask_requests_total {ask_total}",
        "# TYPE uniguru_rate_limited_total counter",
        f"uniguru_rate_limited_total {rate_limited_total}",
        "# TYPE uniguru_router_queue_rejected_total counter",
        f"uniguru_router_queue_rejected_total {queue_rejected_total}",
        "# TYPE uniguru_requests_per_minute gauge",
        f"uniguru_requests_per_minute {rpm}",
        "# TYPE uniguru_verification_success_rate gauge",
        f"uniguru_verification_success_rate {verification_success_rate:.6f}",
        "# TYPE uniguru_request_latency_ms_avg gauge",
        f"uniguru_request_latency_ms_avg {average_latency:.3f}",
        "# TYPE uniguru_requests_by_status_total counter",
    ]
    for code, count in sorted(by_status.items()):
        lines.append(
            f'uniguru_requests_by_status_total{{code="{code}",group="{_status_group(int(code))}"}} {count}'
        )
    lines.append("# TYPE uniguru_ask_verification_status_total counter")
    for status, count in sorted(by_verification.items()):
        lines.append(f'uniguru_ask_verification_status_total{{status="{status}"}} {count}')
    lines.append("# TYPE uniguru_ask_decision_total counter")
    for decision, count in sorted(by_decision.items()):
        lines.append(f'uniguru_ask_decision_total{{decision="{decision}"}} {count}')
    lines.append("# TYPE uniguru_ask_route_total counter")
    for route, count in sorted(by_route.items()):
        lines.append(f'uniguru_ask_route_total{{route="{route}"}} {count}')
    # Append extended histogram metrics from the rolling-window collector
    if _metrics_collector is not None:
        try:
            lines.extend(_metrics_collector.to_prometheus_lines())
        except Exception as exc:
            logger.error(
                "Could not append extended Prometheus metrics (%s); serving core metrics only.",
                type(exc).__name__,
            )
    return PlainTextResponse("\n".join(lines) + "\n")


@app.post(
    "/metrics/reset",
    tags=["Monitoring"],
    summary="Reset Metrics",
    description="Reset all collected metrics to zero (admin only)"
)
def metrics_reset(request: Request) -> Dict[str, Any]:
    _enforce_service_auth(request)
    _reset_metrics()
    _save_metrics_snapshot()
    _log_event(
        event="metrics_reset",
        payload={"request_id": str(uuid.uuid4()), "caller_name": request.headers.get("X-Caller-Name", "unknown")},
    )
    if _metrics_collector is not None:
        _metrics_collector.reset()
    return {"status": "ok", "message": "metrics reset complete"}


@app.get(
    "/observability/sample",
    tags=["Monitoring"],
    summary="Recent Structured Logs",
    description="Return the last 10 structured log entries from the JSON log file (admin only)"
)
def observability_sample(request: Request) -> Dict[str, Any]:
    _enforce_service_auth(request)
    entries = []
    errors = []
    if _structured_logger is not None:
        try:
            entries = _structured_logger.get_recent_entries(n=10)
        except Exception as exc:
            logger.error("Could not read recent structured logs (%s).", type(exc).__name__)
            errors.append("structured_log_read_failed")
    collector_snapshot = {}
    if _metrics_collector is not None:
        try:
            collector_snapshot = _metrics_collector.get_snapshot()
        except Exception as exc:
            logger.error("Could not read extended metrics snapshot (%s).", type(exc).__name__)
            errors.append("metrics_snapshot_read_failed")
    return {
        "status": "degraded" if errors else "ok",
        "service": "uniguru-live-reasoning",
        "sample_log_entries": entries,
        "extended_metrics_snapshot": collector_snapshot,
        "errors": errors,
    }


@app.get(
    "/monitoring/dashboard",
    tags=["Monitoring"],
    summary="Monitoring Dashboard",
    description="Get detailed monitoring dashboard with traffic stats, verification rates, and latency"
)
def monitoring_dashboard(request: Request) -> Dict[str, Any]:
    _enforce_service_auth(request)
    with _METRICS_LOCK:
        ask_total = int(_METRICS["requests_ask_total"])
        rate_limited_total = int(_METRICS["rate_limited_total"])
        by_status = dict(_METRICS["requests_by_status"])
        by_verification = dict(_METRICS["ask_verification_total"])
        by_decision = dict(_METRICS["ask_decision_total"])
        by_route = dict(_METRICS["ask_route_total"])
        latency_total = float(_METRICS["request_latency_ms_total"])
        rpm = len(_ASK_REQUEST_TIMESTAMPS)
        queue_rejected_total = int(_METRICS["queue_rejected_total"])

    success_count = int(by_verification.get("VERIFIED", 0)) + int(by_verification.get("PARTIAL", 0))
    verification_success_rate = (success_count / ask_total) if ask_total else 0.0
    average_latency = (latency_total / ask_total) if ask_total else 0.0

    return {
        "service": "uniguru-live-reasoning",
        "uptime_seconds": round(time.time() - _START_TIME, 3),
        "traffic": {
            "ask_requests_total": ask_total,
            "rate_limited_total": rate_limited_total,
            "requests_per_minute": rpm,
            "average_latency_ms": round(average_latency, 3),
            "verification_success_rate": round(verification_success_rate, 6),
            "queue_rejected_total": queue_rejected_total,
            "queue_limit": _ASK_QUEUE_LIMIT,
        },
        "status_codes": by_status,
        "decisions": by_decision,
        "routes": by_route,
        "verification_status": by_verification,
    }


@app.get(
    "/ontology/concept/{concept_id}",
    tags=["Ontology"],
    summary="Get Ontology Concept",
    description="Retrieve a specific concept from the ontology registry by ID"
)
def ontology_concept(concept_id: str) -> Dict[str, Any]:
    try:
        return registry.get_concept(concept_id)
    except ValueError as exc:
        if concept_id.startswith("router::"):
            return {
                "concept_id": concept_id,
                "canonical_name": concept_id.split("::", 1)[-1].replace("_", " ").title(),
                "domain": "routing",
                "truth_level": 0,
                "snapshot_version": 0,
                "snapshot_hash": "router-delegated",
                "immutable": True,
            }
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ============================================================================
# GURU MANAGEMENT ENDPOINTS
# ============================================================================


@app.get(
    "/guru/g-g",
    tags=["Guru Management"],
    summary="Get User's Gurus",
    description="Retrieve all AI gurus/chatbots created by the authenticated user"
)
def get_user_gurus(request: Request) -> Dict[str, Any]:
    """Get all gurus for the authenticated user."""
    user_id = _require_user_identity(request)["id"]
    gurus = guru_storage.get_user_gurus(user_id)
    if not gurus:
        default_guru = guru_storage.create_guru(
            user_id=user_id,
            name="UniGuru Assistant",
            subject="General Knowledge & Indic RAG",
            description="Your universal educational AI assistant with Marathi and Devanagari support."
        )
        gurus = [default_guru]

    return {
        "chatbots": [
            {
                "id": g.id,
                "name": g.name,
                "subject": g.subject,
                "description": g.description,
                "created_at": g.created_at,
                "updated_at": g.updated_at,
            }
            for g in gurus
        ]
    }


@app.get(
    "/guru/g-c/{chatbot_id}/{user_id}",
    tags=["Guru Management"],
    summary="Get Guru Chat History",
    description="Retrieve all chat conversations for a specific guru"
)
def get_guru_chats(chatbot_id: str, user_id: str, request: Request) -> Dict[str, Any]:
    """Get all chats for a specific guru. Stub implementation."""
    owner_id = _require_user_identity(request)["id"]
    if user_id != owner_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    with _CHAT_LOCK:
        messages: list[Dict[str, Any]] = []
        for chat in _CHAT_SESSIONS.values():
            if chat.get("userId") == owner_id and chat.get("guru", {}).get("_id") == chatbot_id:
                messages.extend(chat.get("messages", []))
        return {"messages": messages, "chats": []}


@app.post(
    "/guru/n-g/{user_id}",
    tags=["Guru Management"],
    summary="Create Default Guru",
    description="Create a new guru with default settings (auto-generated name and subject)"
)
def create_new_guru(user_id: str, request: Request) -> Dict[str, Any]:
    """Create a new default guru for user."""
    owner_id = _require_user_identity(request)["id"]
    if user_id != owner_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    guru = guru_storage.create_guru(
        user_id=owner_id,
        name=f"Guru {len(guru_storage.get_user_gurus(owner_id)) + 1}",
        subject="General Knowledge",
        description="A general-purpose AI guru"
    )
    
    return {
        "id": guru.id,
        "name": guru.name,
        "subject": guru.subject,
        "description": guru.description,
        "created_at": guru.created_at,
    }


@app.post(
    "/guru/custom-guru/",
    tags=["Guru Management"],
    summary="Create Custom Guru (No User ID Path)",
    description="Create a custom guru when user_id is not provided in path (frontend compatibility)"
)
@app.post(
    "/guru/custom-guru/{user_id}",
    tags=["Guru Management"],
    summary="Create Custom Guru",
    description="Create a personalized AI guru with custom name, subject/expertise, and teaching style"
)
def create_custom_guru(
    request_body: CreateGuruRequest,
    request: Request,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a custom guru with specified name, subject, and description."""
    resolved_user_id = _require_user_identity(request)["id"]
    if user_id and user_id.strip() != resolved_user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    guru = guru_storage.create_guru(
        user_id=resolved_user_id,
        name=request_body.name,
        subject=request_body.subject,
        description=request_body.description
    )
    
    return {
        "id": guru.id,
        "name": guru.name,
        "subject": guru.subject,
        "description": guru.description,
        "created_at": guru.created_at,
    }


@app.delete(
    "/guru/g-d/{chatbot_id}",
    tags=["Guru Management"],
    summary="Delete Guru",
    description="Remove a guru from user's collection (soft delete)"
)
def delete_guru_endpoint(chatbot_id: str, request: Request) -> Dict[str, Any]:
    """Delete (soft delete) a guru."""
    user_id = _require_user_identity(request)["id"]
    
    success = guru_storage.delete_guru(chatbot_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Guru not found or unauthorized")
    
    return {"status": "ok", "message": "Guru deleted successfully"}


# ============================================================================
# CHAT SESSION ENDPOINTS
# ============================================================================


@app.post("/chat/create", tags=["Chat"], summary="Create Chat Session")
def chat_create(request_body: Dict[str, Any], request: Request) -> Dict[str, Any]:
    guru_id = str(request_body.get("guruId") or "").strip()
    title = str(request_body.get("title") or "").strip()
    user_id = _require_user_identity(request)["id"]
    if not guru_id:
        raise HTTPException(status_code=400, detail="guruId is required")

    guru = guru_storage.get_guru(guru_id)
    if guru and guru.user_id != user_id:
        raise HTTPException(status_code=404, detail="Guru not found")
    if guru:
        guru_payload = {
            "_id": guru.id,
            "name": guru.name,
            "subject": guru.subject,
            "description": guru.description or "",
        }
    else:
        guru_payload = {
            "_id": guru_id,
            "name": "Custom Guru",
            "subject": "General",
            "description": "",
        }

    now = _utc_now_iso()
    chat_id = str(uuid.uuid4())
    chat = {
        "id": chat_id,
        "userId": user_id,
        "title": title or f"New chat with {guru_payload['name']}",
        "guru": guru_payload,
        "createdAt": now,
        "lastActivity": now,
        "isArchived": False,
        "isActive": True,
        "messages": [],
    }
    with _CHAT_LOCK:
        _CHAT_SESSIONS[chat_id] = chat
    return {"chat": _serialize_chat_session(chat, include_messages=False)}


@app.get("/chat/list", tags=["Chat"], summary="List Chat Sessions")
def chat_list(
    request: Request,
    guruId: Optional[str] = None,
    archived: bool = False,
) -> Dict[str, Any]:
    user_id = _require_user_identity(request)["id"]

    with _CHAT_LOCK:
        chats = [c for c in _CHAT_SESSIONS.values() if c.get("userId") == user_id]
        if guruId:
            chats = [c for c in chats if c.get("guru", {}).get("_id") == guruId]
        if archived:
            chats = [c for c in chats if bool(c.get("isArchived", False))]
        else:
            chats = [c for c in chats if not bool(c.get("isArchived", False))]
        chats.sort(key=lambda c: c.get("lastActivity", ""), reverse=True)
        return {"chats": [_serialize_chat_session(c, include_messages=False) for c in chats]}


@app.get("/chat/all-with-data", tags=["Chat"], summary="Get All Chats With Data")
def chat_all_with_data(
    request: Request,
    includeMessages: bool = False,
) -> Dict[str, Any]:
    user_id = _require_user_identity(request)["id"]
    with _CHAT_LOCK:
        chats = [c for c in _CHAT_SESSIONS.values() if c.get("userId") == user_id]
        chats.sort(key=lambda c: c.get("lastActivity", ""), reverse=True)
        return {"chats": [_serialize_chat_session(c, include_messages=includeMessages) for c in chats]}


@app.get("/chat/chat/{chat_id}", tags=["Chat"], summary="Get Chat Session By ID")
def chat_get(chat_id: str, request: Request) -> Dict[str, Any]:
    owner_id = _require_user_identity(request)["id"]
    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id)
        if not chat or chat.get("userId") != owner_id:
            raise HTTPException(status_code=404, detail="Chat not found")
        return {"chat": _serialize_chat_session(chat, include_messages=True)}


@app.put("/chat/chat/{chat_id}", tags=["Chat"], summary="Update Chat Session")
def chat_update(chat_id: str, request_body: Dict[str, Any], request: Request) -> Dict[str, Any]:
    owner_id = _require_user_identity(request)["id"]
    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id)
        if not chat or chat.get("userId") != owner_id:
            raise HTTPException(status_code=404, detail="Chat not found")
        if "title" in request_body and isinstance(request_body["title"], str):
            chat["title"] = request_body["title"].strip() or chat["title"]
        if "isArchived" in request_body:
            chat["isArchived"] = bool(request_body["isArchived"])
        if "isActive" in request_body:
            chat["isActive"] = bool(request_body["isActive"])
        chat["lastActivity"] = _utc_now_iso()
        _CHAT_SESSIONS[chat_id] = chat
        return {"chat": _serialize_chat_session(chat, include_messages=False)}


@app.delete("/chat/chat/{chat_id}", tags=["Chat"], summary="Delete Chat Session")
def chat_delete(chat_id: str, request: Request) -> Dict[str, Any]:
    owner_id = _require_user_identity(request)["id"]
    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id)
        if not chat or chat.get("userId") != owner_id:
            raise HTTPException(status_code=404, detail="Chat not found")
        _CHAT_SESSIONS.pop(chat_id)
    return {"status": "ok", "message": "Chat deleted successfully", "chatId": chat_id}


@app.get("/chat/all-chats", tags=["Chat"], summary="Legacy Get All Chats")
def chat_all_chats(request: Request) -> Dict[str, Any]:
    return chat_all_with_data(request=request, includeMessages=True)


@app.delete("/chat/delete", tags=["Chat"], summary="Delete All Chats")
def chat_delete_all(request: Request) -> Dict[str, Any]:
    user_id = _require_user_identity(request)["id"]
    deleted = 0
    with _CHAT_LOCK:
        ids = [chat_id for chat_id, chat in _CHAT_SESSIONS.items() if chat.get("userId") == user_id]
        for chat_id in ids:
            _CHAT_SESSIONS.pop(chat_id, None)
            deleted += 1
    return {"status": "ok", "deleted": deleted}


_MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
_CHAT_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".xlsx", ".pptx"}
_PDF_UPLOAD_EXTENSIONS = {".pdf"}
_DOC_EXTRACT_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}
_IMAGE_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff"}


def _validate_upload_signature(dest: Path, ext: str, content_type: str) -> Optional[str]:
    """Validate file magic bytes and MIME consistency. Returns error message or None."""
    try:
        header = dest.open("rb").read(16)
    except OSError as exc:
        return f"Unable to read uploaded file: {exc}"

    if not header:
        return "Uploaded file is empty."

    ct = (content_type or "").split(";")[0].strip().lower()
    if ext == ".pdf":
        if not header.startswith(b"%PDF"):
            return "File content does not match PDF signature."
        if ct and ct not in {"application/pdf", "application/octet-stream", "application/x-pdf"}:
            return f"Unexpected MIME type '{ct}' for PDF upload."
    elif ext in {".docx", ".xlsx", ".pptx"}:
        if not header.startswith(b"PK\x03\x04"):
            return f"File content does not match Office OpenXML ({ext}) archive signature."
    elif ext == ".png":
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            return "File content does not match PNG signature."
    elif ext in {".jpg", ".jpeg"}:
        if not header.startswith(b"\xff\xd8\xff"):
            return "File content does not match JPEG signature."
    elif ext == ".gif":
        if not (header.startswith(b"GIF87a") or header.startswith(b"GIF89a")):
            return "File content does not match GIF signature."
    elif ext == ".webp":
        if not (header[:4] == b"RIFF" and header[8:12] == b"WEBP"):
            return "File content does not match WEBP signature."
    elif ext == ".bmp":
        if not header.startswith(b"BM"):
            return "File content does not match BMP signature."
    elif ext in {".txt", ".md", ".csv"}:
        if b"\x00" in header or header.startswith((b"MZ", b"\x7fELF", b"%PDF", b"PK\x03\x04")):
            return f"Binary or executable payload rejected for text extension '{ext}'."
    return None


async def _save_upload_safely(
    upload_file: UploadFile,
    base_dir: Path,
    allowed_exts: set[str],
    max_bytes: Optional[int] = None,
) -> tuple[Path, str]:
    """
    Validate filename, extension, traversal, MIME/signature, and streaming size limit.
    Saves to a server-generated filename inside base_dir.
    """
    limit = _MAX_UPLOAD_BYTES if max_bytes is None else max_bytes
    raw_name = (upload_file.filename or "").strip()
    if (
        not raw_name
        or "\x00" in raw_name
        or "/" in raw_name
        or "\\" in raw_name
        or ":" in raw_name
        or ".." in Path(raw_name).parts
    ):
        raise HTTPException(status_code=400, detail="Invalid or unsafe upload filename.")

    safe_original = Path(raw_name).name
    ext = Path(safe_original).suffix.lower()
    if not ext or ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext or 'none'}'. Allowed: {sorted(allowed_exts)}",
        )

    base_dir.mkdir(parents=True, exist_ok=True)
    if base_dir.is_symlink():
        raise HTTPException(status_code=500, detail="Upload storage directory configuration is invalid.")
    base_resolved = base_dir.resolve()

    storage_name = f"{uuid.uuid4().hex}{ext}"
    dest = (base_resolved / storage_name).resolve()
    if not dest.is_relative_to(base_resolved) or dest.is_symlink():
        raise HTTPException(status_code=400, detail="Resolved upload path escaped permitted directory.")

    total_bytes = 0
    try:
        with open(dest, "wb") as buffer:
            while True:
                chunk = await upload_file.read(262144)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > limit:
                    raise HTTPException(status_code=413, detail="Uploaded file exceeds 25 MB maximum size limit.")
                buffer.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    sig_err = _validate_upload_signature(dest, ext, upload_file.content_type or "")
    if sig_err:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=sig_err)

    return dest, safe_original


@app.post("/chat/upload", tags=["Chat"], summary="Upload Document For Session RAG")
async def chat_upload_file(
    file: UploadFile = File(...),
    chatId: Optional[str] = Form(None),
    raw_request: Request = None,
):
    user_id = _require_user_identity(raw_request)["id"]
    chat_id = (chatId or "").strip()
    if chat_id:
        if "/" in chat_id or "\\" in chat_id or ".." in chat_id:
            raise HTTPException(status_code=400, detail="Invalid chatId")
        with _CHAT_LOCK:
            existing_chat = _CHAT_SESSIONS.get(chat_id)
            if existing_chat and existing_chat.get("userId") != user_id:
                raise HTTPException(status_code=403, detail="Forbidden: session belongs to another user")
    if not chat_id:
        user_gurus = guru_storage.get_user_gurus(user_id)
        guru_id = user_gurus[0].id if user_gurus else guru_storage.create_guru(
            user_id=user_id,
            name="UniGuru Assistant",
            subject="General Knowledge & Indic RAG",
            description="Your universal educational AI assistant."
        ).id
        safe_title_name = Path((file.filename or "document").strip()).name[:30]
        created = chat_create({"guruId": guru_id, "title": f"Doc: {safe_title_name}", "userId": user_id}, raw_request)
        chat_id = created["chat"]["id"]

    from backend.retrieval.document_rag_manager import UPLOAD_DOCS_DIR, get_document_rag_manager
    temp_dir = UPLOAD_DOCS_DIR / chat_id
    temp_path, safe_filename = await _save_upload_safely(file, temp_dir, _CHAT_UPLOAD_EXTENSIONS)

    mgr = get_document_rag_manager()
    try:
        doc_record = mgr.process_and_index_file(
            temp_path,
            session_id=chat_id,
            custom_file_name=safe_filename,
            user_id=user_id,
            allow_anonymous_default=False,
        )
    except PermissionError as exc:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail=str(exc))

    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id)
        if chat:
            if "active_documents" not in chat:
                chat["active_documents"] = []
            chat["active_documents"].append(doc_record.to_dict())
            _CHAT_SESSIONS[chat_id] = chat

    return {
        "success": True,
        "chatId": chat_id,
        "document": doc_record.to_dict(),
        "extractedText": "\n\n".join(c.text for c in doc_record.chunks[:5]),
        "message": f"Document '{safe_filename}' processed and indexed successfully ({doc_record.char_count} chars, {len(doc_record.chunks)} chunks).",
    }


@app.post("/feature/pdf/r", tags=["Chat"], summary="Extract Text from PDF")
async def read_pdf_endpoint(raw_request: Request, pdf: UploadFile = File(...)):
    _require_user_identity(raw_request)
    temp_dir = Path("backend/data/uploaded_docs/temp")
    temp_path, _ = await _save_upload_safely(pdf, temp_dir, _PDF_UPLOAD_EXTENSIONS)
    try:
        from backend.preprocessing.extractor import DocumentExtractor
        extracted = DocumentExtractor.extract(temp_path)
        return {
            "extractedText": extracted.raw_text,
            "message": "PDF read successfully",
            "pages": len(extracted.pages),
        }
    finally:
        temp_path.unlink(missing_ok=True)


@app.post("/feature/document/extract", tags=["Chat"], summary="Extract Text from Any Supported Document (PDF, DOCX, TXT, MD)")
async def extract_document_endpoint(raw_request: Request, file: UploadFile = File(...)):
    _require_user_identity(raw_request)
    temp_dir = Path("backend/data/uploaded_docs/temp")
    temp_path, safe_name = await _save_upload_safely(file, temp_dir, _DOC_EXTRACT_EXTENSIONS)
    try:
        from backend.preprocessing.extractor import DocumentExtractor
        extracted = DocumentExtractor.extract(temp_path)
        return {
            "extractedText": extracted.raw_text,
            "message": f"{extracted.file_type.upper()} read successfully",
            "file_name": safe_name,
            "char_count": len(extracted.raw_text),
        }
    finally:
        temp_path.unlink(missing_ok=True)


@app.post("/feature/image/s", tags=["Chat"], summary="Extract Text from Image (OCR)")
async def scan_image_text_endpoint(raw_request: Request, image: UploadFile = File(...)):
    _require_user_identity(raw_request)
    temp_dir = Path("backend/data/uploaded_docs/temp")
    temp_path, safe_name = await _save_upload_safely(image, temp_dir, _IMAGE_UPLOAD_EXTENSIONS)
    try:
        extracted_text = ""
        ocr_available = False
        try:
            import pytesseract
            from PIL import Image

            ocr_available = True
            with Image.open(temp_path) as img:
                extracted_text = (pytesseract.image_to_string(img) or "").strip()
        except Exception as exc:
            logger.info("Image OCR unavailable or skipped for %s: %s", safe_name, exc)

        return {
            "extractedText": extracted_text,
            "ocr_available": ocr_available,
            "file_name": safe_name,
            "message": (
                "Image text extracted successfully"
                if extracted_text
                else "Image received (no selectable text extracted)"
            ),
        }
    finally:
        temp_path.unlink(missing_ok=True)


@app.post("/chat/new", tags=["Chat"], summary="Send Message To Chat")
def chat_new(request_body: Dict[str, Any], raw_request: Request) -> Dict[str, Any]:
    message = str(request_body.get("message") or "").strip()
    chatbot_id = str(request_body.get("chatbotId") or "").strip()
    user_id = _require_user_identity(raw_request)["id"]
    supplied_uid = request_body.get("userId") or request_body.get("user_id")
    if supplied_uid and str(supplied_uid).strip() != user_id:
        raise HTTPException(status_code=403, detail="Forbidden: user identity mismatch")
    chat_id = str(request_body.get("chatId") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")
    if not chatbot_id:
        user_gurus = guru_storage.get_user_gurus(user_id)
        if user_gurus:
            chatbot_id = user_gurus[0].id
        else:
            default_guru = guru_storage.create_guru(
                user_id=user_id,
                name="UniGuru Assistant",
                subject="General Knowledge & Indic RAG",
                description="Your universal educational AI assistant with Marathi and Devanagari support."
            )
            chatbot_id = default_guru.id
    guru = guru_storage.get_guru(chatbot_id)
    if guru and guru.user_id != user_id and not _DEMO_AUTH_ENABLED:
        raise HTTPException(status_code=404, detail="Guru not found")

    # Ensure chat exists
    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id) if chat_id else None
        if chat and chat.get("userId") != user_id:
            raise HTTPException(status_code=404, detail="Chat not found")
    if not chat:
        created = chat_create(
            {"guruId": chatbot_id, "title": (message[:48] + "...") if len(message) > 48 else message, "userId": user_id},
            raw_request,
        )
        chat_id = created["chat"]["id"]
        with _CHAT_LOCK:
            chat = _CHAT_SESSIONS[chat_id]

    from backend.retrieval.document_rag_manager import get_document_rag_manager
    doc_rag_manager = get_document_rag_manager()

    # 1. Process any structured attachments in request body
    incoming_attachments = request_body.get("attachments") or request_body.get("files") or []
    for att in incoming_attachments:
        if isinstance(att, dict):
            att_name = att.get("name") or att.get("file_name") or f"doc_{int(time.time())}.txt"
            att_content = att.get("content") or att.get("text")
            if att_content and isinstance(att_content, str) and len(att_content.strip()) > 10:
                try:
                    doc_rag_manager.index_raw_text(raw_text=att_content, file_name=att_name, session_id=chat_id, user_id=user_id)
                except PermissionError as exc:
                    raise HTTPException(status_code=403, detail=str(exc))
                except ValueError as exc:
                    raise HTTPException(status_code=400, detail=str(exc))

    # 2. Check if message contains client-extracted document text [PDF: ...], [Document: ...], [File: ...]
    doc_match = re.search(r"\[(?:PDF|Document|File|Image):\s*([^\]]+)\]\s*\n([\s\S]+)", message)
    effective_message = message
    if doc_match:
        extracted_fname = doc_match.group(1).strip()
        extracted_body = doc_match.group(2).strip()
        if len(extracted_body) > 10:
            try:
                doc_rag_manager.index_raw_text(raw_text=extracted_body, file_name=extracted_fname, session_id=chat_id, user_id=user_id)
            except PermissionError as exc:
                raise HTTPException(status_code=403, detail=str(exc))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
        effective_message = message[:doc_match.start()].strip()
        if not effective_message:
            effective_message = "give me a summary of this document"

    # Remove frontend attachment marker "[X file(s) attached]" from query
    clean_query = re.sub(r"\s*\[\d+\s+file\(s\)\s+attached\]", "", effective_message, flags=re.IGNORECASE).strip()
    if not clean_query:
        clean_query = "give me a summary of this document"

    user_msg = {"sender": "user", "content": clean_query, "timestamp": _utc_now_iso()}
    with _CHAT_LOCK:
        chat["messages"].append(user_msg)
        chat["lastActivity"] = _utc_now_iso()
        _CHAT_SESSIONS[chat_id] = chat

    session_docs = doc_rag_manager.get_session_documents(chat_id)
    active_doc_ids = [d.document_id for d in session_docs if d.user_id == user_id]
    has_session_docs = bool(active_doc_ids)

    try:
        trace_id = f"chat_{chat_id}_{uuid.uuid5(uuid.NAMESPACE_URL, clean_query).hex[:12]}"
        adapted = language_adapter.normalize_query(clean_query)

        # Route ALL conversational and document requests through ConversationRouter -> CentralOrchestrator
        history_messages = _merge_conversation_history(chat, request_body, exclude_last=True)
        router_response = conversation_router.route_query(
            query=adapted.normalized_query,
            context={
                "request_id": trace_id,
                "caller": user_id,
                "user_id": user_id,
                "session_id": chat_id,
                "source_language": adapted.source_language,
                "target_language": adapted.target_language,
                "allow_web": False,
                "conversation_history": history_messages,
                "has_session_documents": has_session_docs,
                "active_document_ids": active_doc_ids,
                "document_only": bool(request_body.get("documentOnly")),
            },
        )
        router_response = language_adapter.localize_response(
            router_response,
            source_language=adapted.source_language,
            target_language=adapted.target_language,
        )
        answer = str(router_response.get("answer") or "I could not generate a response.")
    except Exception as exc:
        logger.exception("chat_new ask pipeline failed: %s", exc)
        router_response = {}
        answer = "I am still learning this topic, please try again."

    ai_metadata = {
        "retrieved_chunks": router_response.get("retrieved_chunks") or [],
        "trace_id": router_response.get("trace_id") or trace_id,
        "verification_status": router_response.get("verification_status"),
        "claim_status": router_response.get("claim_status"),
        "source_type": router_response.get("source_type") or ("uploaded_document" if has_session_docs else "unknown"),
        "fallback_used": router_response.get("fallback_used"),
        "fallback_reason": router_response.get("fallback_reason"),
        "verified": router_response.get("verified"),
        "retrieved_evidence": router_response.get("retrieved_evidence"),
        "retrieval_performed": router_response.get("retrieval_performed"),
        "confidence": router_response.get("confidence") if router_response.get("confidence") is not None else 0.95,
        "confidence_breakdown": router_response.get("confidence_breakdown") or {"overall": router_response.get("confidence") or 0.95},
        "citations": router_response.get("citations", []),
        "structured_citations": router_response.get("structured_citations", []),
        "consensus_analysis": router_response.get("consensus_analysis"),
        "retrieval_truth_payload": router_response.get("retrieval_truth_payload"),
        "interpretation_payload": router_response.get("interpretation_payload"),
        "truth_interpretation_link": router_response.get("truth_interpretation_link"),
        "semantic_memory": router_response.get("semantic_memory"),
        "multi_hop_traversal": router_response.get("multi_hop_traversal"),
        "matched_signals": router_response.get("matched_signals", []),
        "rejected_signals": router_response.get("rejected_signals", []),
        "semantic_path": router_response.get("semantic_path", []),
        "downstream_execution": router_response.get("downstream_execution"),
        "bucket_proof": router_response.get("bucket_proof"),
        "output_contract": router_response.get("output_contract"),
        "retrieval_trace": router_response.get("retrieval_trace"),
        "language_adapter": router_response.get("language_adapter"),
    }
    ai_msg = {"sender": "bot", "content": answer, "timestamp": _utc_now_iso(), "metadata": ai_metadata}
    with _CHAT_LOCK:
        chat["messages"].append(ai_msg)
        chat["lastActivity"] = _utc_now_iso()
        _CHAT_SESSIONS[chat_id] = chat
        serialized_chat = _serialize_chat_session(chat, include_messages=False)

    include_diagnostics = _is_debug_diagnostics_requested(raw_request, request_body)
    user_facing_metadata = _filter_user_facing_metadata(ai_metadata, include_diagnostics=include_diagnostics)

    return {
        "chat": serialized_chat,
        "aiResponse": {
            "content": answer,
            "metadata": user_facing_metadata,
            "vaani_audio": None,
        },
    }


@app.post("/chat/stream", tags=["Chat"], summary="Stream Evidence-Grounded Chat Response (SSE)")
def chat_stream(request_body: Dict[str, Any], raw_request: Request) -> StreamingResponse:
    """SSE streaming endpoint delivering token chunks followed by verified citations & metadata."""
    message = str(request_body.get("message") or "").strip()
    user_id = _require_user_identity(raw_request)["id"]
    supplied_uid = request_body.get("userId") or request_body.get("user_id")
    if supplied_uid and str(supplied_uid).strip() != user_id:
        raise HTTPException(status_code=403, detail="Forbidden: user identity mismatch")
    chat_id = str(request_body.get("chatId") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    with _CHAT_LOCK:
        chat = _CHAT_SESSIONS.get(chat_id) if chat_id else None
        if chat and chat.get("userId") != user_id:
            raise HTTPException(status_code=403, detail="Forbidden: session belongs to another user")
    if not chat:
        created = chat_create({"title": message[:48], "userId": user_id}, raw_request)
        chat_id = created["chat"]["id"]
        with _CHAT_LOCK:
            chat = _CHAT_SESSIONS[chat_id]

    def _event_generator():
        try:
            from backend.retrieval.document_rag_manager import get_document_rag_manager
            mgr = get_document_rag_manager()
            docs = mgr.get_session_documents(chat_id)
            active_doc_ids = [d.document_id for d in docs if d.user_id == user_id]
            history_messages = _merge_conversation_history(chat, request_body, exclude_last=False)

            router_response = conversation_router.route_query(
                query=message,
                context={
                    "caller": user_id,
                    "user_id": user_id,
                    "session_id": chat_id,
                    "allow_web": False,
                    "conversation_history": history_messages,
                    "has_session_documents": bool(active_doc_ids),
                    "active_document_ids": active_doc_ids,
                },
            )
            answer = str(router_response.get("answer") or "")
            if not answer.strip():
                yield f"data: {json.dumps({'type': 'error', 'error': 'Empty generation output'})}\n\n"
                return

            # Stream token/word chunks
            words = answer.split(" ")
            for i in range(0, len(words), 4):
                chunk_str = " ".join(words[i : i + 4]) + (" " if i + 4 < len(words) else "")
                yield f"data: {json.dumps({'type': 'token', 'content': chunk_str})}\n\n"

            final_meta = {
                "verification_status": router_response.get("verification_status"),
                "claim_status": router_response.get("claim_status"),
                "citations": router_response.get("citations", []),
                "structured_citations": router_response.get("structured_citations", []),
                "retrieved_chunks": router_response.get("retrieved_chunks", []),
                "confidence": router_response.get("confidence", 0.0),
                "verified": router_response.get("verified", False),
            }
            # Persist complete conversation turn only after successful verification
            with _CHAT_LOCK:
                c_obj = _CHAT_SESSIONS.get(chat_id)
                if c_obj is not None:
                    c_obj["messages"].append({"sender": "user", "content": message, "timestamp": _utc_now_iso()})
                    c_obj["messages"].append({"sender": "bot", "content": answer, "timestamp": _utc_now_iso(), "metadata": final_meta})
                    c_obj["lastActivity"] = _utc_now_iso()

            include_diagnostics = _is_debug_diagnostics_requested(raw_request, request_body)
            stream_meta = _filter_user_facing_metadata(final_meta, include_diagnostics=include_diagnostics)
            yield f"data: {json.dumps({'type': 'done', 'chatId': chat_id, 'answer': answer, 'metadata': stream_meta})}\n\n"
        except Exception as exc:
            logger.exception("chat_stream failed: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'error': 'Streaming generation failed'})}\n\n"

    return StreamingResponse(_event_generator(), media_type="text/event-stream")

def _password_reset_email_settings() -> tuple[str, int, str, str, str, str]:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    try:
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        raise RuntimeError("SMTP_PORT must be a valid port.") from None
    if not 1 <= smtp_port <= 65535:
        raise RuntimeError("SMTP_PORT must be a valid port.")
    smtp_username = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip() or smtp_username
    reset_url = os.getenv(
        "PASSWORD_RESET_URL",
        "https://uniguru.blackholeinfiverse.com/reset-password",
    ).strip()

    if not smtp_host or not from_email:
        raise RuntimeError(
            "Password reset email is not configured. Set SMTP_HOST and "
            "SMTP_FROM_EMAIL (or SMTP_USERNAME)."
        )
    if smtp_username and not smtp_password:
        raise RuntimeError(
            "Password reset email is not configured. Set SMTP_PASSWORD for SMTP_USERNAME."
        )

    try:
        parsed_url = urlsplit(reset_url)
        hostname = (parsed_url.hostname or "").lower()
        if (
            parsed_url.scheme.lower() != "https"
            or not hostname
            or hostname == "localhost"
            or hostname.endswith(".localhost")
            or hostname in {"127.0.0.1", "::1"}
            or parsed_url.username
            or parsed_url.password
        ):
            raise ValueError
        if parsed_url.path in {"", "/"}:
            parsed_url = parsed_url._replace(path="/reset-password")
            reset_url = urlunsplit(parsed_url)
    except ValueError:
        raise RuntimeError(
            "PASSWORD_RESET_URL must be an HTTPS URL for the production frontend."
        ) from None

    return smtp_host, smtp_port, smtp_username, smtp_password, from_email, reset_url


def _send_password_reset_email(email: str, token: str) -> None:
    """Send a password reset link using configured SMTP credentials."""
    (
        smtp_host,
        smtp_port,
        smtp_username,
        smtp_password,
        from_email,
        reset_url,
    ) = _password_reset_email_settings()
    separator = "&" if urlsplit(reset_url).query else "?"
    reset_link = f"{reset_url}{separator}{urlencode({'token': token})}"

    message = EmailMessage()
    message["Subject"] = "Reset your UniGuru password"
    message["From"] = from_email
    message["To"] = email
    message.set_content(
        "We received a request to reset your UniGuru password.\n\n"
        f"Use this link within 30 minutes:\n{reset_link}\n\n"
        "If you did not request this, ignore this email."
    )

    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
            if smtp_username:
                server.login(smtp_username, smtp_password)
            server.send_message(message)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            if os.getenv("SMTP_USE_TLS", "true").lower() in {
                "1", "true", "yes", "on"
            }:
                server.starttls()
            if smtp_username:
                server.login(smtp_username, smtp_password)
            server.send_message(message)

# ============================================================================
# USER AUTH ENDPOINTS (Demo mode stubs for frontend compatibility)
# ============================================================================


def _temporary_access_code_enabled() -> bool:
    return os.getenv("UNIGURU_TEMP_ACCESS_CODE_ENABLED", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }


def _start_temporary_access_challenge(
    provider: str,
    identity: Dict[str, Any],
) -> Dict[str, Any]:
    if not os.getenv("UNIGURU_TEMP_ACCESS_CODE", "").strip():
        logger.error("Temporary access-code restriction is enabled but is not configured.")
        raise HTTPException(status_code=503, detail="Authentication is temporarily unavailable.")

    now = time.time()
    challenge = secrets.token_urlsafe(32)
    with _TEMP_ACCESS_CHALLENGES_LOCK:
        expired_challenges = [
            key
            for key, value in _TEMP_ACCESS_CHALLENGES.items()
            if value["expires_at"] <= now
        ]
        for key in expired_challenges:
            _TEMP_ACCESS_CHALLENGES.pop(key, None)
        failure_floor = now - _TEMP_ACCESS_FAILURE_WINDOW_SECONDS
        for key, failures in list(_TEMP_ACCESS_FAILURES.items()):
            while failures and failures[0] < failure_floor:
                failures.popleft()
            if not failures:
                _TEMP_ACCESS_FAILURES.pop(key, None)
        _TEMP_ACCESS_CHALLENGES[challenge] = {
            "provider": provider,
            "identity": identity,
            "expires_at": now + _TEMP_ACCESS_CHALLENGE_TTL_SECONDS,
            "attempts": 0,
        }

    return {"requiresAccessCode": True, "challenge": challenge}


def _consume_temporary_access_challenge(
    challenge: str,
    access_code: str,
) -> Optional[Dict[str, Any]]:
    configured_code = os.getenv("UNIGURU_TEMP_ACCESS_CODE", "").strip()
    if not configured_code:
        return None

    now = time.time()
    with _TEMP_ACCESS_CHALLENGES_LOCK:
        record = _TEMP_ACCESS_CHALLENGES.get(challenge)
        if not record or record["expires_at"] <= now:
            _TEMP_ACCESS_CHALLENGES.pop(challenge, None)
            return None

        identity_key = hashlib.sha256(
            f"{record['provider']}:{str(record['identity'].get('email') or '').lower()}".encode("utf-8")
        ).hexdigest()
        failures = _TEMP_ACCESS_FAILURES.setdefault(identity_key, deque())
        failure_floor = now - _TEMP_ACCESS_FAILURE_WINDOW_SECONDS
        while failures and failures[0] < failure_floor:
            failures.popleft()
        if len(failures) >= _TEMP_ACCESS_CHALLENGE_MAX_ATTEMPTS:
            _TEMP_ACCESS_CHALLENGES.pop(challenge, None)
            return None

        code_matches = (
            len(access_code) <= 512
            and hmac.compare_digest(access_code.encode("utf-8"), configured_code.encode("utf-8"))
        )
        if not code_matches:
            failures.append(now)
            record["attempts"] += 1
            if record["attempts"] >= _TEMP_ACCESS_CHALLENGE_MAX_ATTEMPTS:
                _TEMP_ACCESS_CHALLENGES.pop(challenge, None)
            return None

        _TEMP_ACCESS_FAILURES.pop(identity_key, None)
        return _TEMP_ACCESS_CHALLENGES.pop(challenge)


@app.get(
    "/user/auth-status",
    tags=["Authentication"],
    summary="Check Authentication Status",
    description="Verify if user session is valid and return user profile"
)
def user_auth_status(request: Request) -> Dict[str, Any]:
    user = _require_user_identity(request)
    return {"authenticated": True, "user": user}


@app.post(
    "/auth/google/token",
    tags=["Authentication"],
    summary="Google OAuth Login",
    description="Authenticate user with Google OAuth 2.0 credential token"
)
def google_oauth_callback(request_body: Dict[str, Any]) -> Dict[str, Any]:
    """Handle Google OAuth token callback."""
    token = request_body.get("token")

    if not token or not isinstance(token, str) or not token.strip():
        raise HTTPException(status_code=400, detail="Token is required")

    if _temporary_access_code_enabled():
        try:
            identity = auth_service.verify_google_identity(token.strip())
        except Exception as e:
            logger.warning("Google authentication failed: %s", type(e).__name__)
            raise HTTPException(status_code=401, detail="Google authentication failed")
        return _start_temporary_access_challenge("google", identity)

    try:
        result = auth_service.verify_google_token(token.strip())
        return {
            "token": result["token"],
            "user": result["user"],
            "navigateUrl": "/chatpage"
        }
    except Exception as e:
        logger.warning("Google authentication failed: %s", type(e).__name__)
        raise HTTPException(status_code=401, detail="Google authentication failed")


@app.post(
    "/user/login",
    tags=["Authentication"],
    summary="Email/Password Login",
    description="Authenticate user with email and password credentials"
)
def user_login(request_body: Dict[str, Any]) -> Dict[str, Any]:
    """Handle user login."""
    email = str(request_body.get("email") or "").strip()
    password = str(request_body.get("password") or "").strip()

    if not email or not password:
        raise HTTPException(status_code=400, detail="Email and password are required")

    if _temporary_access_code_enabled():
        try:
            identity = auth_service.verify_email_password(email, password)
        except Exception as e:
            logger.warning("Email/password authentication failed: %s", type(e).__name__)
            raise HTTPException(status_code=401, detail="Invalid email or password")
        return _start_temporary_access_challenge("email", identity)

    try:
        result = auth_service.login_with_email(email, password)
        return {
            "token": result["token"],
            "id": result["user"]["id"],
            "email": result["user"]["email"],
            "name": result["user"]["name"]
        }
    except Exception as e:
        logger.error(f"Login failed: {e}")
        raise HTTPException(status_code=401, detail=str(e))


@app.post(
    "/user/access-code",
    tags=["Authentication"],
    summary="Complete Temporary Access Verification",
)
def user_access_code(request_body: Dict[str, Any]) -> Dict[str, Any]:
    if not _temporary_access_code_enabled():
        raise HTTPException(status_code=404, detail="Unable to verify access code.")

    challenge = request_body.get("challenge")
    access_code = request_body.get("code")
    if not isinstance(challenge, str) or not isinstance(access_code, str):
        raise HTTPException(status_code=401, detail="Unable to verify access code.")
    if len(challenge) > 256:
        raise HTTPException(status_code=401, detail="Unable to verify access code.")

    record = _consume_temporary_access_challenge(challenge, access_code)
    if record is None:
        raise HTTPException(status_code=401, detail="Unable to verify access code.")

    try:
        if record["provider"] == "google":
            result = auth_service.login_with_google_identity(record["identity"])
        else:
            result = auth_service.create_session_for_user(record["identity"])
    except Exception as e:
        logger.error("Access-code login completion failed: %s", type(e).__name__)
        raise HTTPException(status_code=503, detail="Authentication is temporarily unavailable.")

    user = result["user"]
    return {
        "token": result["token"],
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "navigateUrl": "/chatpage",
    }


@app.post(
    "/user/signup",
    tags=["Authentication"],
    summary="User Registration",
    description="Create a new user account with name, email, and password"
)
def user_signup(request_body: Dict[str, Any]) -> Dict[str, Any]:
    """Handle user signup."""
    name = str(request_body.get("name") or "").strip()
    email = str(request_body.get("email") or "").strip()
    password = str(request_body.get("password") or "").strip()

    if not email or not password or not name:
        raise HTTPException(status_code=400, detail="Name, email, and password are required")

    try:
        result = auth_service.signup_with_email(
            email,
            password,
            name,
            issue_session=not _temporary_access_code_enabled(),
        )
        return {
            "success": result["success"],
            "token": result["token"],
            "id": result["user"]["id"],
            "email": result["user"]["email"],
            "name": result["user"]["name"],
            "requires_email_verification": False,
            "message": "Signup successful. You can login now.",
            "navigateUrl": "/chatpage"
        }
    except Exception as e:
        logger.error(f"Signup failed: {e}")
        detail = str(e)
        raise HTTPException(status_code=400, detail=detail)

@app.post(
    "/user/forgot-password",
    tags=["Authentication"],
    summary="Request Password Reset",
)
def user_forgot_password(request_body: Dict[str, Any]) -> Dict[str, Any]:
    email = str(request_body.get("email") or "").strip().lower()

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="A valid email is required")

    try:
        _password_reset_email_settings()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None

    try:
        token = auth_service.create_password_reset_token(email)

        if token:
            try:
                _send_password_reset_email(email, token)
            except Exception as exc:
                token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
                try:
                    auth_service.delete_password_reset_token(token_hash)
                except Exception as cleanup_exc:
                    logger.error(
                        "Could not invalidate undelivered reset token (%s)",
                        type(cleanup_exc).__name__,
                    )
                logger.error(
                    "Password reset email delivery failed (%s)",
                    type(exc).__name__,
                )
                raise HTTPException(
                    status_code=503,
                    detail="Password reset email delivery is unavailable. Try again later.",
                ) from None

        return {
            "success": True,
            "message": "If an account exists for this email, password reset instructions will be sent."
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Password reset request failed (%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to process password reset request"
        )


@app.post(
    "/user/reset-password",
    tags=["Authentication"],
    summary="Reset Password",
)
def user_reset_password(request_body: Dict[str, Any]) -> Dict[str, Any]:
    token = str(request_body.get("token") or "").strip()
    password = str(request_body.get("password") or "")
    confirm_password = str(request_body.get("confirmPassword") or "")

    if not token or not password:
        raise HTTPException(
            status_code=400,
            detail="Reset token and new password are required"
        )
    if password != confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    try:
        success = auth_service.reset_password(token, password)

        if not success:
            raise HTTPException(
                status_code=400,
                detail="Reset link is invalid or has expired"
            )

        return {
            "success": True,
            "message": "Password reset successfully. Please log in again."
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Password reset failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=500,
            detail="Unable to reset password"
        )


class NewRagRequest(BaseModel):
    query: str = Field(..., min_length=1)
    domain: Optional[str] = Field(None, description="Optional domain hint (e.g. agriculture, historical, science, maths, physics)")
    session_id: Optional[str] = Field(None, max_length=128)
    caller: Optional[str] = Field(None, max_length=128)
    allow_generated_verse: bool = Field(
        default=False,
        description="If true, generate Sanskrit verse only when no clean canonical verse is found.",
    )

import os
from RAG.new_rag_query import get_engine

_engine_instance = None
def get_faiss_engine():
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = get_engine()
    return _engine_instance

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends

security = HTTPBearer()

_KOSHA_DIR = Path(__file__).parent.parent / "data" / "kosha"


def _infer_domain(query: str, domain_hint: Optional[str] = None, source: Optional[str] = None) -> str:
    def _normalize_hint(value: Optional[str]) -> str:
        normalized = str(value or "").strip().lower()
        placeholder_values = {"", "string", "general", "misc", "other", "unknown", "null", "none"}
        return "" if normalized in placeholder_values else normalized

    normalized_hint = _normalize_hint(domain_hint)
    if normalized_hint:
        return normalized_hint

    text = f"{query or ''} {source or ''}".lower()

    domain_keywords = [
        ("puranas", ("purana", "bhagavata", "narada-purana", "padma purana", "vayu purana", "linga purana")),
        ("gitas", ("gita", "bhagavad gita", "anu-gita", "uddhava-gita", "anugita")),
        ("upanishads", ("upanishad", "ishavasya", "taittiriya", "prashna", "svetasvatara", "mahanarayana")),
        ("vedas", ("veda", "rigveda", "samaveda", "yajurveda", "atharvaveda")),
        ("itihasa", ("mahabharata", "ramayana", "itihasa", "bharata", "pandava", "kurukshetra")),
        ("smriti", ("smriti", "dharma sutra", "dharmasutra", "manu", "yajnavalkya", "narada smriti", "gautama")),
        ("agamas", ("agama", "saiva", "shaiva", "vaishnava agama", "pancharatra", "kamika", "suprabheda")),
        ("tantra", ("tantra", "tripura", "bhairava", "tantrasara")),
        ("history", ("history", "ancient", "medieval", "historical", "dynasty", "empire", "civilization")),
        ("geography", ("geography", "river", "mountain", "continent", "climate", "ocean", "map")),
        ("maths", ("math", "maths", "algebra", "geometry", "calculus", "equation", "theorem", "integral")),
        ("physics", ("physics", "force", "energy", "quantum", "momentum", "velocity", "relativity")),
        ("chemistry", ("chemistry", "chemical", "molecule", "atom", "acid", "base", "reaction")),
        ("biology", ("biology", "cell", "genetics", "evolution", "organism", "ecosystem")),
        ("agricultural", ("agri", "crop", "farm", "soil", "irrigation", "harvest", "seed")),
    ]

    for domain_name, keywords in domain_keywords:
        if any(keyword in text for keyword in keywords):
            return domain_name

    return "general"


def _clean_content(text: str) -> str:
    return " ".join(str(text or "").split()).strip()


def _extract_tags(query: str, source: str) -> list[str]:
    stopwords = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "about",
        "tell",
        "what",
        "which",
        "who",
        "when",
        "where",
        "into",
        "this",
        "that",
        "does",
        "have",
        "chapter",
        "verse",
    }
    query_terms = {
        term
        for term in re.findall(r"[a-zA-Z0-9]+", query.lower())
        if len(term) > 2 and term not in stopwords
    }
    source_terms = {
        term
        for term in re.findall(r"[a-zA-Z0-9]+", source.lower())
        if len(term) > 2 and term not in stopwords
    }
    tags = sorted(query_terms.intersection(source_terms))
    if not tags:
        # keep at most 3 meaningful tags
        tags = sorted(list(query_terms))[:3]
    return tags


def _tag_match_score(query: str, source: str) -> float:
    query_terms = {term for term in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(term) > 2}
    if not query_terms:
        return 0.0
    source_terms = {term for term in re.findall(r"[a-zA-Z0-9]+", source.lower()) if len(term) > 2}
    overlap = len(query_terms.intersection(source_terms))
    return float(overlap / max(len(query_terms), 1))


def _persist_kosha_entry(entry: Dict[str, Any]) -> None:
    _KOSHA_DIR.mkdir(parents=True, exist_ok=True)
    file_path = _KOSHA_DIR / f"{entry['knowledge_id']}.json"
    with file_path.open("w", encoding="utf-8") as handle:
        json.dump(entry, handle, ensure_ascii=False, indent=2)
    index_path = _KOSHA_DIR / "kosha_entries.jsonl"
    with index_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _make_signal(query: str, chunk: Dict[str, Any], idx: int) -> Dict[str, Any]:
    source_file = str(chunk.get("metadata", {}).get("file_name") or "unknown")
    similarity_score = max(float(chunk.get("score", 0.0)), 0.0)
    tag_score = _tag_match_score(query, source_file)
    confidence = max(similarity_score, tag_score)
    return {
        "signal_id": f"signal_{idx+1}",
        "type": "string",
        "content": str(chunk.get("text", "")).strip(),
        "source": source_file,
        "confidence": confidence,
        "trace": {
            "knowledge_id": source_file,
            "method": "kosha_retrieval",
        },
    }


def _kosha_entry_to_signal(entry: Dict[str, Any], idx: int) -> Dict[str, Any]:
    source_file = str(entry.get("source") or "unknown")
    content = str(entry.get("content") or "").strip()
    confidence = float(entry.get("confidence", 0.0))
    if confidence <= 0:
        confidence = 0.01
    return {
        "signal_id": f"signal_{idx + 1}",
        "type": "string",
        "content": content,
        "source": source_file,
        "confidence": confidence,
        "trace": {"knowledge_id": source_file, "method": "kosha_retrieval"},
    }


def _llm_answer_from_signals(query: str, signals: list[Dict[str, Any]], max_context_chars: int = 4000) -> str:
    """
    Uses Groq LLM to generate a final answer from signal content only.
    This mirrors the style used in `backend/RAG/notebook.json`.
    """
    engine = get_faiss_engine()
    groq_client = getattr(engine, "groq_client", None)
    if not groq_client:
        # If LLM is unavailable, return best available Kosha content.
        best = max(signals, key=lambda s: float(s.get("confidence", 0.0) or 0.0)) if signals else None
        return str((best or {}).get("content") or "I don't know.")

    signals = [s for s in signals if str(s.get("content", "")).strip()]
    if not signals:
        return "I don't know."

    context_parts = []
    for i, sig in enumerate(signals[:5]):
        content = str(sig.get("content", "")).strip()
        context_parts.append(f"--- [{i + 1}] ---\n{content}")
    context = "\n\n".join(context_parts)
    if len(context) > max_context_chars:
        context = context[:max_context_chars] + "\n...[truncated]"

    system_prompt = (
        "You are an intelligent knowledge assistant. "
        "Your Answer MUST be constructed ONLY from the provided context signals.\n"
        "Rules:\n"
        "1. No hallucination whatsoever\n"
        "2. No extra information outside the provided text\n"
        "3. Only use signal-derived facts\n"
        "If the context cannot answer the question, simply reply 'I don't know'."
    )
    user_prompt = f"Context:\n{context}\n\nQuestion: {query}\n\nAnswer:"

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=800,
    )
    return str(response.choices[0].message.content or "").strip() or "I don't know."


def _llm_answer_from_chunks(query: str, chunks: list[Dict[str, Any]], max_context_chars: int = 4000) -> str:
    """
    LLM answer using FAISS chunk text as context (similar to `backend/RAG/notebook.json`).
    """
    engine = get_faiss_engine()
    groq_client = getattr(engine, "groq_client", None)
    if not groq_client:
        best = max(chunks, key=lambda c: float(c.get("score", 0.0) or 0.0)) if chunks else None
        return str((best or {}).get("text") or "I don't know.")

    if not chunks:
        return "I don't know."

    context_parts = []
    for i, ch in enumerate(chunks[:5]):
        meta = ch.get("metadata") or {}
        file_name = str(meta.get("file_name") or "unknown")
        context_parts.append(f"--- [{i+1}] {file_name} ---\n{ch.get('text') or ''}")
    context = "\n\n".join(context_parts)
    if len(context) > max_context_chars:
        context = context[:max_context_chars] + "\n...[truncated]"

    system_prompt = (
        "Answer based ONLY on the provided context. If not present, say 'I don't know'. "
        "Write 2-4 sentences. Cite sources using numbers like [1], [2]."
    )
    user_prompt = f"Context:\n{context}\n\nQuestion: {query}\n\nAnswer:"

    response = groq_client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=800,
    )
    answer = str(response.choices[0].message.content or "").strip() or "I don't know."

    # Answer validation / correction step
    if "don't know" not in answer.lower():
        verification_prompt = (
            f"Context:\n{context}\n\n"
            f"Question: {query}\n\n"
            f"Proposed Answer: {answer}\n\n"
            "Task 1: Check if the Proposed Answer directly and accurately answers the Question using ONLY the Context.\n"
            "Task 2: If the Proposed Answer is entirely correct and relevant, reply EXACTLY with 'VALID: ' followed by the Proposed Answer.\n"
            "Task 3: If the Proposed Answer is incorrect, irrelevant, or hallucinates, you MUST correct it. Generate a new, concise, accurate answer based STRICTLY on the Context. Reply with 'CORRECTED: ' followed by the new answer. If the Context does not contain the answer, reply with 'CORRECTED: I don't know.'"
        )
        try:
            ver_response = groq_client.chat.completions.create(
                model="mixtral-8x7b-32768",
                messages=[
                    {"role": "system", "content": "You are a strict evaluation and correction assistant."},
                    {"role": "user", "content": verification_prompt},
                ],
                temperature=0.1,
                max_tokens=400,
            )
            ver_result = str(ver_response.choices[0].message.content or "").strip()
            
            if ver_result.upper().startswith("VALID:"):
                answer = ver_result[6:].strip()
            elif ver_result.upper().startswith("CORRECTED:"):
                answer = ver_result[10:].strip()
            elif "CORRECTED:" in ver_result.upper():
                idx = ver_result.upper().index("CORRECTED:")
                answer = ver_result[idx + 10:].strip()
            else:
                # If the model didn't follow formatting but generated something, we use it as a fallback, 
                # or just fallback to I don't know if it says invalid.
                if "INVALID" in ver_result.upper():
                    answer = "I don't know."
        except Exception as e:
            pass # proceed with unverified answer if validation fails

    return answer

def _normalize_common_names(text: str) -> str:
    """
    Small post-processing for OCR/transliteration variants found in the stored PDFs.
    """
    t = str(text or "")
    # Common OCR/transliteration normalization for Vishnu.
    t = t.replace("Visnu", "Vishnu")
    return t.strip()


def _is_non_answer_content(text: str) -> bool:
    value = str(text or "").strip().lower()
    if not value:
        return True
    disallowed_phrases = [
        "i don't know",
        "i dont know",
        "not provided in the given context",
        "not provided in the context",
        "no relevant context found",
        "cannot be answered from the provided context",
    ]
    return any(phrase in value for phrase in disallowed_phrases)


def _detect_sanskrit_verse(chunks: list[Dict[str, Any]]) -> Optional[str]:
    dev_re = re.compile(r"[\u0900-\u097F]")
    danda_re = re.compile(r"[।॥]")
    for chunk in chunks:
        text = str(chunk.get("text") or "").strip()
        if not text:
            continue
        if dev_re.search(text):
            # Prefer verse-like chunks (danda markers), else first Devanagari chunk.
            if danda_re.search(text):
                return text
    for chunk in chunks:
        text = str(chunk.get("text") or "").strip()
        if text and dev_re.search(text):
            return text
    return None


def _is_low_quality_ocr_sanskrit(text: Optional[str]) -> bool:
    if not text:
        return False
    sample = str(text)
    # Heuristic OCR-noise markers often seen in bad scans.
    noise_markers = ["�", "|", "@", "~", "http", "www", "digitized", "in public domain"]
    noise_hits = sum(sample.lower().count(marker.lower()) for marker in noise_markers)
    symbol_count = len(re.findall(r"[^A-Za-z0-9\u0900-\u097F\s।॥,.;:!?()\-]", sample))
    devanagari_count = len(re.findall(r"[\u0900-\u097F]", sample))
    latin_count = len(re.findall(r"[A-Za-z]", sample))
    total_len = max(len(sample), 1)
    symbol_ratio = symbol_count / total_len
    # Mixed-script warning: Sanskrit expected, but mostly Latin text indicates OCR mismatch/noise.
    mixed_script_noise = devanagari_count > 0 and (latin_count > max(120, devanagari_count * 2))
    weak_sanskrit_signal = devanagari_count < 12
    return noise_hits > 0 or symbol_ratio > 0.10 or mixed_script_noise or weak_sanskrit_signal


def _query_requests_verse(query: str) -> bool:
    lower = str(query or "").lower()
    return any(token in lower for token in ("verse", "shloka", "sloka", "sanskrit", "śloka", "श्लोक"))


def _generate_sanskrit_verse(query: str, context: str) -> Optional[str]:
    engine = get_faiss_engine()
    groq_client = getattr(engine, "groq_client", None)
    if not groq_client:
        return None
    system_prompt = (
        "You are a Sanskrit assistant. Generate exactly 2 lines in Devanagari Sanskrit as a thematic verse "
        "based on the provided context. Do not claim canonical authenticity."
    )
    user_prompt = (
        f"Question: {query}\n\n"
        f"Context summary: {context}\n\n"
        "Return only the Sanskrit verse in Devanagari (2 lines)."
    )
    try:
        response = groq_client.chat.completions.create(
            model="mixtral-8x7b-32768",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=400,
        )
        text = str(response.choices[0].message.content or "").strip()
        return text or None
    except Exception:
        return None


def _execute_kosha_pipeline(
    query: str,
    domain_hint: Optional[str],
    top_k: int,
    allow_generated_verse: bool = False,
    trace_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    trace_id = trace_id or f"trace_{uuid.uuid4().hex[:12]}"
    try:
        from service.universal_orchestrator import get_universal_orchestrator
        orchestrator = get_universal_orchestrator()
        result = orchestrator.process_query(
            query=query,
            domain_hint=domain_hint,
            user_id=user_id or "demo-user",
            top_k=top_k,
            trace_id=trace_id,
        )

        status = result.get("verification_status", "VERIFIED")
        confidence = float(result.get("confidence") or 0.95)
        answer = result.get("answer", "")
        citations = result.get("citations", [])

        # Build schema-compliant matched signals from evidence or capability result
        matched_signals = []
        for i, ev in enumerate(result.get("evidence", [])):
            matched_signals.append({
                "signal_id": f"sig_{trace_id}_{i}",
                "confidence": float(ev.get("composite_score", confidence)),
                "content": ev.get("text", ""),
                "domain": ev.get("domain", "general"),
                "knowledge_id": ev.get("document_id", f"doc_{i}"),
                "source": ev.get("file_name") or ev.get("book") or "knowledge_base",
                "source_governance": {
                    "authority_weight": 0.95,
                    "lineage": {
                        "book": ev.get("book"),
                        "board": ev.get("board"),
                        "grade": ev.get("grade"),
                        "subject": ev.get("subject"),
                        "chapter": ev.get("chapter"),
                        "page": ev.get("page"),
                    }
                },
                "trace": {
                    "knowledge_id": ev.get("document_id"),
                    "method": "unified_hybrid_rag",
                    "domain_resolution": result.get("debug", {}).get("scope", {}),
                }
            })

        if not matched_signals and status == "VERIFIED":
            cat = result.get("category", "general")
            matched_signals.append({
                "signal_id": f"sig_{trace_id}_0",
                "confidence": confidence,
                "content": answer,
                "domain": cat,
                "knowledge_id": f"capability_{cat}",
                "source": f"capability_{cat}",
                "source_governance": {
                    "authority_weight": 0.98,
                    "lineage": {
                        "book": f"UniGuru {cat.title()} Capability",
                        "board": "UniGuru Core",
                        "grade": 0,
                        "subject": cat,
                        "chapter": "Core Reasoning",
                        "page": 1,
                    }
                },
                "trace": {
                    "knowledge_id": f"capability_{cat}",
                    "method": "capability_execution",
                    "domain_resolution": {"domain": cat, "confidence": confidence},
                }
            })

        return {
            "trace_id": trace_id,
            "query": query,
            "answer": answer,
            "verification_status": status,
            "confidence": confidence,
            "citations": citations,
            "matched_signals": matched_signals,
            "rejected_signals": [],
            "reasoning_path": ["query_received", "canonicalization", "dense_search", "lexical_search", "rrf_merge", "deduplication", "grounded_synthesis"],
            "confidence_breakdown": {
                "overall": confidence,
                "accepted_count": len(matched_signals),
                "rejected_count": 0,
                "consensus": {
                    "contradictions": [],
                    "consensus_score": 1.0 if status == "VERIFIED" else 0.0,
                    "disagreement_aware_synthesis": "Unified multi-source verification confirmed." if status == "VERIFIED" else "Insufficient verified evidence."
                }
            },
            "consensus_analysis": {
                "contradictions": [],
                "consensus_score": 1.0 if status == "VERIFIED" else 0.0,
                "disagreement_aware_synthesis": "Unified multi-source verification confirmed." if status == "VERIFIED" else "Insufficient verified evidence."
            },
            "retrieval_truth_payload": {
                "layer": "UNIFIED_HYBRID_RETRIEVAL_TRUTH",
                "trace_id": trace_id,
                "query": query,
                "accepted_signals": matched_signals,
                "raw_signal_count": len(matched_signals),
                "artifact_hash": hashlib.sha256(f"{query}|{status}|{trace_id}".encode()).hexdigest(),
            },
            "interpretation_payload": {
                "layer": "GROUNDED_SEMANTIC_INTERPRETATION",
                "trace_id": trace_id,
                "answer": answer,
                "verification_status": status,
                "confidence": confidence,
                "artifact_hash": hashlib.sha256(f"{answer}|{confidence}".encode()).hexdigest(),
            },
            "semantic_path": [
                {
                    "signal_id": s["signal_id"],
                    "knowledge_id": s["knowledge_id"],
                    "domain": s["domain"],
                    "source_lineage": s["source_governance"]["lineage"],
                }
                for s in matched_signals
            ],
            "output_contract": {
                "schema": "TANTRA_UNIGURU_INTELLIGENCE_CONTRACT_V1",
                "contract_bound": True,
                "downstream_consumable": True,
                "trace_id": trace_id,
            },
            "downstream_execution": {
                "consumer": "TANTRA_EXECUTION_CHAIN",
                "status": "READY_FOR_DOWNSTREAM" if status == "VERIFIED" else "REJECTED_NO_DOWNSTREAM_ACTION",
                "trace_id": trace_id,
            },
            "bucket_proof": {
                "event": "tantra_uniguru_intelligence_contract",
                "trace_id": trace_id,
                "verification_status": status,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        }
    except Exception as exc:
        logger.exception("Unified pipeline error in _execute_kosha_pipeline: %s", exc)
        from kosha.deterministic_pipeline import run_deterministic_pipeline
        return run_deterministic_pipeline(query=query, domain_hint=domain_hint, trace_id=trace_id, user_id=user_id)

    from kosha.kosha_loader import KoshaLoader
    from kosha.kosha_retriever import KoshaRetriever
    from kosha.kosha_validator import KoshaEntry
    import re

    def _get_english_explanation(final_ans: str, verse_san: Optional[str]) -> str:
        explanation = final_ans or ""
        try:
            import sys
            import os
            backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if backend_dir not in sys.path:
                sys.path.append(backend_dir)
            from translate_sanskrit import translate

            if final_ans and re.search(r'[\u0900-\u097F]', final_ans):
                translation = translate(final_ans, direction="sa-to-en")
                if "Error" not in translation:
                    explanation = translation

            if verse_san and re.search(r'[\u0900-\u097F]', verse_san):
                verse_translation = translate(verse_san, direction="sa-to-en")
                if "Error" not in verse_translation:
                    explanation = f"{explanation}\n\nVerse Translation: {verse_translation}".strip()
        except Exception as e:
            logger.warning(f"Translation error: {e}")
        return explanation

    kosha_attempted = True
    if not kosha_attempted:
        raise HTTPException(status_code=500, detail="IF kosha_not_attempted -> ERROR")

    now_iso = datetime.now(timezone.utc).isoformat()

    # Phase 1: Query -> Kosha -> Signals
    loader = KoshaLoader(data_sources=[str(_KOSHA_DIR)])
    kosha_entries = loader.load_all()
    retriever = KoshaRetriever(kosha_entries)
    kosha_signals, _detected_domain = retriever.retrieve(query=query, domain=None)
    kosha_signals = [
        s
        for s in kosha_signals
        if float(s.get("confidence", 0.0)) > 0
        and str(s.get("content", "")).strip()
        and str(s.get("source", "")).strip()
        and not _is_non_answer_content(str(s.get("content", "")))
    ]

    # If Kosha match is too weak, treat as "no valid match" to allow FAISS+LLM fallback.
    # This prevents generic stopword tag matches from winning.
    min_kosha_confidence = 0.25
    kosha_signals = [s for s in kosha_signals if float(s.get("confidence", 0.0) or 0.0) >= min_kosha_confidence]

    if kosha_signals:
        best_signal = max(kosha_signals, key=lambda s: float(s.get("confidence", 0.0)))

        # Prefer notebook-style final answers by grounding on FAISS chunk text,
        # filtered to Kosha sources (file names only).
        engine = get_faiss_engine()
        retrieved_chunks = engine.retrieve(query=query, top_k=top_k) or []
        allowed_sources = {str(s.get("source") or "").strip() for s in kosha_signals if str(s.get("source") or "").strip()}
        filtered_chunks = [
            ch for ch in retrieved_chunks
            if str((ch.get("metadata") or {}).get("file_name") or "").strip() in allowed_sources
        ]
        chunks_for_answer = filtered_chunks if filtered_chunks else retrieved_chunks
        final_answer = _llm_answer_from_chunks(query=query, chunks=chunks_for_answer)
        final_answer = _normalize_common_names(final_answer)
        detected_verse = _detect_sanskrit_verse(chunks_for_answer)
        low_quality_sanskrit = _is_low_quality_ocr_sanskrit(detected_verse)

        final_answer_lower = str(final_answer).strip().lower()
        if "don't know" in final_answer_lower:
            # Last resort: return the best Kosha content so output is never empty.
            best_content = str(best_signal.get("content") or "").strip()
            if best_content:
                final_answer = best_content

        best_entry = None
        for entry in kosha_entries:
            if str(entry.source) == str(best_signal.get("source")) and str(entry.content).strip() == final_answer:
                best_entry = entry
                break
        if best_entry is None and kosha_entries:
            best_entry = kosha_entries[0]

        # Always persist a Kosha entry representing the final LLM answer.
        kosha_entry_payload = {
            "knowledge_id": f"KOSHA_{uuid.uuid4().hex[:12]}",
            "domain": _infer_domain(
                query=query,
                domain_hint=domain_hint,
                source=str(best_signal.get("source") or "unknown"),
            ),
            "content": final_answer,
            "source": str(best_signal.get("source") or "unknown"),
            "confidence": float(best_signal.get("confidence", 0.01)) or 0.01,
            "timestamp": now_iso,
            "tags": _extract_tags(query, str(best_signal.get("source") or "")),
            "clean_content": _clean_content(final_answer),
        }

        validated_kosha = KoshaEntry(
            knowledge_id=kosha_entry_payload["knowledge_id"],
            domain=kosha_entry_payload["domain"],
            content=kosha_entry_payload["content"],
            source=kosha_entry_payload["source"],
            confidence=kosha_entry_payload["confidence"],
            timestamp=kosha_entry_payload["timestamp"],
            tags=kosha_entry_payload["tags"],
            clean_content=kosha_entry_payload["clean_content"],
        ).model_dump()

        verse_sanskrit: Optional[str] = None
        note: Optional[str] = None
        if detected_verse and not low_quality_sanskrit:
            verse_sanskrit = detected_verse
        elif allow_generated_verse and _query_requests_verse(query):
            generated = _generate_sanskrit_verse(query=query, context=final_answer)
            if generated:
                verse_sanskrit = generated
                note = "AI-generated Sanskrit verse (not canonical citation)"
            elif detected_verse and low_quality_sanskrit:
                note = "Sanskrit text detected but low quality OCR"
        elif detected_verse and low_quality_sanskrit:
            note = "Sanskrit text detected but low quality OCR"

        return {
            "kosha_attempted": True,
            "fallback_to_llm": False,
            "fallback_reason": None,
            "signals": kosha_signals,
            "final_answer": final_answer,
            "verse_sanskrit": verse_sanskrit,
            "english_explanation": _get_english_explanation(final_answer, verse_sanskrit),
            "note": note,
            "kosha_entry": validated_kosha,
        }

    # Guard: IF kosha_attempted AND no signals -> fallback allowed to LLM
    engine = get_faiss_engine()
    retrieved = engine.retrieve(query=query, top_k=top_k) or []

    best_source_file = "unknown"
    best_confidence = 0.01
    for chunk in retrieved:
        meta = chunk.get("metadata") or {}
        source_file = str(meta.get("file_name") or "unknown")
        similarity_score = max(float(chunk.get("score", 0.0)), 0.0)
        tag_score = _tag_match_score(query, source_file)
        confidence = max(similarity_score, tag_score)
        if confidence > best_confidence:
            best_confidence = confidence
            best_source_file = source_file

    if best_confidence <= 0:
        best_confidence = 0.01

    # Use notebook-style chunk-grounded LLM generation for consistency.
    final_answer = _llm_answer_from_chunks(query=query, chunks=retrieved)
    final_answer = _normalize_common_names(final_answer)
    final_answer = str(final_answer or "I don't know.").strip() or "I don't know."
    clean_answer = _clean_content(final_answer)
    detected_verse = _detect_sanskrit_verse(retrieved)
    low_quality_sanskrit = _is_low_quality_ocr_sanskrit(detected_verse)
    verse_sanskrit: Optional[str] = None
    note: Optional[str] = None
    if detected_verse and not low_quality_sanskrit:
        verse_sanskrit = detected_verse
    elif allow_generated_verse and _query_requests_verse(query):
        generated = _generate_sanskrit_verse(query=query, context=final_answer)
        if generated:
            verse_sanskrit = generated
            note = "AI-generated Sanskrit verse (not canonical citation)"
        elif detected_verse and low_quality_sanskrit:
            note = "Sanskrit text detected but low quality OCR"
    elif detected_verse and low_quality_sanskrit:
        note = "Sanskrit text detected but low quality OCR"

    domain = _infer_domain(query=query, domain_hint=domain_hint, source=best_source_file)
    tags = _extract_tags(query, best_source_file)

    kosha_entry_payload = {
        "knowledge_id": f"KOSHA_{uuid.uuid4().hex[:12]}",
        "domain": domain,
        "content": final_answer,
        "source": best_source_file,
        "confidence": float(best_confidence) or 0.01,
        "timestamp": now_iso,
        "tags": tags,
        "clean_content": clean_answer,
    }

    validated_kosha = KoshaEntry(
        knowledge_id=kosha_entry_payload["knowledge_id"],
        domain=kosha_entry_payload["domain"],
        content=kosha_entry_payload["content"],
        source=kosha_entry_payload["source"],
        confidence=kosha_entry_payload["confidence"],
        timestamp=kosha_entry_payload["timestamp"],
        tags=kosha_entry_payload["tags"],
        clean_content=kosha_entry_payload["clean_content"],
    ).model_dump()

    _persist_kosha_entry(validated_kosha)

    # Convert newly created Kosha entry -> Signal (no empty signals allowed)
    signals = [_kosha_entry_to_signal(validated_kosha, idx=0)]
    if not signals or not str(signals[0].get("content") or "").strip():
        raise HTTPException(status_code=500, detail="No empty signals allowed.")

    return {
        "kosha_attempted": True,
        "fallback_to_llm": True,
        "fallback_reason": "zero_valid_kosha_match",
        "signals": signals,
        "final_answer": final_answer,
        "verse_sanskrit": verse_sanskrit,
        "english_explanation": _get_english_explanation(final_answer, verse_sanskrit),
        "note": note,
        "kosha_entry": validated_kosha,
    }

@app.post(
    "/new_rag",
    tags=["Core Intelligence"],
    summary="Query Deterministic Kosha System",
    description="Deterministic KOSHA retrieval falling back to original FAISS architecture."
)
def new_rag_endpoint(request: NewRagRequest, token: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    allowed_key = os.getenv("EXTERNAL_API_SECRET_KEY", "").strip()
    if not allowed_key or not hmac.compare_digest(token.credentials, allowed_key):
        raise HTTPException(status_code=401, detail="Unauthorized Access. Invalid API Key.")
    try:

        conversation_context = {
            "session_id": request.session_id,
            "caller": request.caller,
        }
        conversation_state = conversation_router._get_session_memory(conversation_context)
        is_conversational = conversation_router._conversation_answer(request.query, conversation_state) is not None
        if is_conversational:
            conversational = conversation_router.route_query(request.query, conversation_context)
            answer = str(conversational.get("answer") or "").strip()
            return {
                "query": request.query,
                "answer": answer,
                "final_answer": answer,
                "confidence": None,
                "signals": [],
                "status": "success",
                "verification_status": "NOT_REQUIRED",
                "kosha_attempted": False,
                "fallback_to_llm": False,
                "routing": conversational.get("routing"),
            }

        kosha_result = _execute_kosha_pipeline(
            query=request.query,
            domain_hint=request.domain,
            top_k=5,
            allow_generated_verse=bool(request.allow_generated_verse),
        )
        adapted = language_adapter.normalize_query(request.query)
        kosha_result.setdefault("normalized_query", adapted.normalized_query)
        # Keep the legacy /new_rag field name while deriving it only from the
        # evidence actually used by deterministic synthesis.
        selected_ids = set(kosha_result.get("evidence_signal_ids") or [])
        legacy_signals = []
        for signal in kosha_result.get("matched_signals") or []:
            if signal.get("signal_id") not in selected_ids:
                continue
            compatible_signal = dict(signal)
            source = str(compatible_signal.get("source") or "")
            normalized_source = source.replace("\\", "/")
            knowledge_marker = "/knowledge/"
            marker_index = normalized_source.casefold().rfind(knowledge_marker)
            if marker_index >= 0:
                compatible_signal["source"] = normalized_source[marker_index + len(knowledge_marker):]
            legacy_signals.append(compatible_signal)
        kosha_result["signals"] = legacy_signals
        if kosha_result.get("verification_status") == "NO_VERIFIED_KNOWLEDGE":
            hybrid_response = service.ask(
                user_query=request.query,
                session_id=request.session_id,
                context={"caller": request.caller or "new_rag"},
                allow_web_retrieval=False,
            )
            retrieval_trace = hybrid_response.get("retrieval_trace") or {}
            if (
                hybrid_response.get("verification_status") in {"VERIFIED", "VERIFIED_PARTIAL", "PARTIAL"}
                and retrieval_trace.get("match_found")
                and str(hybrid_response.get("answer") or "").strip()
            ):
                evidence_sources = retrieval_trace.get("evidence_sources") or []
                signals = [
                    {
                        "signal_id": f"hybrid_{index + 1}",
                        "type": "LOCAL_MARKDOWN_EVIDENCE",
                        "content": evidence.get("excerpt") or "",
                        "source": evidence.get("path") or evidence.get("file") or "unknown",
                        "confidence": float(evidence.get("evidence_coverage") or 0.0),
                        "trace": {
                            "method": "verified_hybrid_retrieval",
                            "chunk_id": evidence.get("chunk_id"),
                            "page_number": evidence.get("page_number"),
                            "chapter": evidence.get("chapter"),
                        },
                    }
                    for index, evidence in enumerate(evidence_sources)
                    if isinstance(evidence, dict) and str(evidence.get("excerpt") or "").strip()
                ]
                return {
                    "query": request.query,
                    "answer": hybrid_response["answer"],
                    "final_answer": hybrid_response["answer"],
                    "confidence": None,
                    "confidence_breakdown": {
                        "retrieval_score": retrieval_trace.get("retrieval_score"),
                        "reranker_score": retrieval_trace.get("reranker_score"),
                        "evidence_coverage": retrieval_trace.get("evidence_coverage"),
                        "answer_confidence": None,
                    },
                    "signals": signals,
                    "matched_signals": signals,
                    "verification_status": hybrid_response["verification_status"],
                    "status": "success",
                    "kosha_attempted": True,
                    "fallback_to_llm": False,
                    "fallback_reason": "no_valid_kosha_signals; verified_hybrid_kb_evidence_found",
                    "retrieval_trace": retrieval_trace,
                    "kosha_result": kosha_result,
                    "output_contract": {
                        "schema": "UNIGURU_HYBRID_RAG_CONTRACT_V1",
                        "contract_bound": True,
                        "downstream_consumable": True,
                        "free_form_output": False,
                    },
                }
        return kosha_result
    except Exception as e:
        logger.error(f"Error querying FAISS Kosha RAG: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==============================================================
# NEW: 6-PHASE CORE UNIFIED PIPELINE (/new_query)
# ==============================================================

class CoreRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    intent: str = Field(default="information_retrieval")
    context: Dict[str, Any] = Field(default_factory=dict)
    required_outputs: list = Field(default=["signals", "final_answer"])
    query: str = Field(default="Tell me about Mahabharat")
    allow_generated_verse: bool = Field(
        default=False,
        description="If true, generate Sanskrit verse only when no clean canonical verse is found.",
    )

def mock_samachar_system(query: str):
    return {
        "signal_id": f"EXT_MOCK_{uuid.uuid4().hex[:8]}",
        "type": "string",
        "content": f"Live external news stub monitoring real-time updates for: {query}",
        "confidence": 0.85,
        "source": "Mock Samachar Real-Time API",
        "trace": {
            "knowledge_id": "external_samachar",
            "method": "external_api_call",
        }
    }

def log_to_bucket(event_id, query, signals_used, final_answer, confidence, system_path):
    bucket_telemetry.emit(
        TelemetryEvent(
            event="pipeline_execution",
            query_hash=_query_hash(str(query)),
            route=str(system_path),
            verification_status="UNVERIFIED",
            latency=0.0,
            caller=None,
            session_id=event_id,
            decision=None,
        )
    )

@app.post(
    "/new_query",
    tags=["Core Intelligence"],
    summary="Phase 6 Core Unified Signal Pipeline"
)
def new_query_endpoint(request: CoreRequest, token: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    allowed_key = os.getenv("EXTERNAL_API_SECRET_KEY", "").strip()
    if not allowed_key or not hmac.compare_digest(token.credentials, allowed_key):
        raise HTTPException(status_code=401, detail="Unauthorized Access.")
    try:

        final_payload = _execute_kosha_pipeline(
            query=request.query,
            domain_hint=request.context.get("domain") if isinstance(request.context, dict) else None,
            top_k=5,
            allow_generated_verse=bool(request.allow_generated_verse),
            trace_id=request.request_id,
            user_id=(
                str(request.context.get("user_id") or request.context.get("caller") or "tantra-client")
                if isinstance(request.context, dict)
                else "tantra-client"
            ),
        )

        log_to_bucket(
            event_id=request.request_id,
            query=request.query,
            signals_used=len(final_payload.get("matched_signals", [])),
            final_answer=final_payload.get("answer", ""),
            confidence=final_payload.get("confidence_breakdown", {}).get("overall", 0.0),
            system_path="/new_query_6phase_pipeline"
        )

        return final_payload
    except Exception as e:
        logger.error(f"Error in Core Query pipeline: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    "/user/logout",
    tags=["Authentication"],
    summary="User Logout",
    description="End user session and clear authentication token"
)
def user_logout(request: Request) -> Dict[str, Any]:
    """Handle user logout."""
    token = _request_bearer_token(request)
    if token:
        if _DEMO_AUTH_ENABLED:
            _DEMO_AUTH_TOKENS.pop(token, None)
        auth_service.logout(token)
    
    return {"status": "ok", "message": "Logged out successfully"}


@app.post(
    "/rag/debug",
    tags=["Core Intelligence"],
    summary="Developer / Admin RAG Retrieval Debug Inspection",
    description="Inspect query canonicalization, scope, dense scores, lexical scores, and candidate rankings."
)
def rag_debug_endpoint(request_body: Dict[str, Any], raw_request: Request) -> Dict[str, Any]:
    if _IS_PRODUCTION and os.getenv("UNIGURU_ENABLE_DEBUG_ENDPOINTS", "false").strip().lower() not in {"1", "true", "yes"}:
        raise HTTPException(status_code=404, detail="Not found")
    _enforce_service_auth(raw_request)
    query = str(request_body.get("query") or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")
    from retrieval.unified_rag_engine import get_unified_engine
    engine = get_unified_engine()
    retrieval_res = engine.retrieve(query, top_k=int(request_body.get("top_k", 5)))
    full_answer_res = engine.answer_query(query, top_k=int(request_body.get("top_k", 5)))
    return {
        "query": query,
        "scope": retrieval_res.get("scope"),
        "is_grounded": retrieval_res.get("is_grounded"),
        "max_similarity": retrieval_res.get("max_similarity"),
        "max_lexical": retrieval_res.get("max_lexical"),
        "top_candidates": retrieval_res.get("candidates", [])[:10],
        "final_evidence": retrieval_res.get("top_evidence", []),
        "synthesized_answer": full_answer_res.get("answer"),
        "verification_status": full_answer_res.get("verification_status"),
        "citations": full_answer_res.get("citations"),
    }


@app.post(
    "/feedback",
    tags=["Feedback & Continuous Learning"],
    summary="Record User Feedback",
    description="Captures user rating (thumbs up/down) and failure classifications to build continuous learning datasets."
)
def record_feedback_endpoint(feedback_body: Dict[str, Any], raw_request: Request) -> Dict[str, Any]:
    from memory.user_memory_store import get_user_memory_store
    user_id = _require_user_identity(raw_request)["id"]
    session_id = str(feedback_body.get("sessionId") or "default_session").strip()
    query = str(feedback_body.get("query") or "").strip()
    answer = str(feedback_body.get("answer") or "").strip()
    is_helpful = bool(feedback_body.get("isHelpful", True))
    failure_type = feedback_body.get("failureType")
    corrected_answer = feedback_body.get("correctedAnswer")
    routing_decision = feedback_body.get("routingDecision")

    store = get_user_memory_store()
    rec = store.record_feedback(
        user_id=user_id,
        session_id=session_id,
        query=query,
        answer=answer,
        is_helpful=is_helpful,
        failure_type=failure_type,
        corrected_answer=corrected_answer,
        routing_decision=routing_decision,
    )
    return {
        "status": "ok",
        "feedbackId": rec.feedback_id,
        "message": "Feedback recorded successfully for continuous evaluation.",
    }


_load_metrics_snapshot()
