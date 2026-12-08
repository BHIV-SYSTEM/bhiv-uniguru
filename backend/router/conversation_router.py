from __future__ import annotations
from collections import OrderedDict
import logging
import threading

logger = logging.getLogger("uniguru.conversation_router")

import hashlib
import os
import re
import threading
import time
import uuid
import requests
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from service.live_service import LiveUniGuruService
from service.query_classifier import QueryType, classify_query
try:
    from router.followup_handler import (
        FollowupIntent,
        apply_followup_fallback,
        build_followup_synthesis_instruction,
        detect_followup_instruction,
        extract_previous_qa,
    )
except ImportError:
    from backend.router.followup_handler import (
        FollowupIntent,
        apply_followup_fallback,
        build_followup_synthesis_instruction,
        detect_followup_instruction,
        extract_previous_qa,
    )
try:
    from core.llm_config import resolve_llm_endpoint_config
except ImportError:
    from backend.core.llm_config import resolve_llm_endpoint_config
try:
    from retrieval.india_qa_store import lookup_india_qa
except ModuleNotFoundError as exc:
    if exc.name not in {
        "retrieval", "retrieval.india_qa_store"
    }:
        raise

    try:
        from backend.retrieval.india_qa_store import lookup_india_qa
    except ModuleNotFoundError as exc:
        if exc.name != "backend.retrieval.india_qa_store":
            raise

        def lookup_india_qa(query: str):
            return None


class QueryRoutingType(str, Enum):
    KNOWLEDGE_QUERY = "KNOWLEDGE_QUERY"
    SYSTEM_QUERY = "SYSTEM_QUERY"
    WORKFLOW_QUERY = "WORKFLOW_QUERY"
    TOOL_QUERY = "TOOL_QUERY"
    GENERAL_LLM_QUERY = "GENERAL_LLM_QUERY"


class RouteTarget(str, Enum):
    ROUTE_UNIGURU = "ROUTE_UNIGURU"
    ROUTE_LLM = "ROUTE_LLM"
    ROUTE_WORKFLOW = "ROUTE_WORKFLOW"
    ROUTE_SYSTEM = "ROUTE_SYSTEM"


_SYSTEM_PATTERNS = (
    r"\bsudo\b",
    r"\brm\s+-",
    r"\bdel\s+",
    r"\bformat\s+",
    r"\bshutdown\b",
    r"\brestart\b",
    r"\bsystemctl\b",
    r"\bpowershell\b",
    r"\bcmd\.exe\b",
)

_WORKFLOW_PATTERNS = (
    r"\bcreate\b.*\b(ticket|task|workflow|incident|approval)\b",
    r"\bupdate\b.*\b(ticket|task|workflow|incident|approval)\b",
    r"\bapprove\b.*\b(request|workflow|task|ticket)\b",
    r"\bschedule\b.*\b(call|meeting|job|workflow|task)\b",
    r"\bstart\b.*\bworkflow\b",
    r"\btrigger\b.*\bworkflow\b",
)

_TOOL_PATTERNS = (
    r"\buse\b.*\btool\b",
    r"\binvoke\b.*\bapi\b",
    r"\bexecute\b.*\bscript\b",
    r"\brun\b.*\b(sql|query|tool)\b",
)

_KNOWLEDGE_PATTERNS = (
    r"^(what|who|when|where|why|how)\b",
    r"\bexplain\b",
    r"\bdefine\b",
    r"\btell me about\b",
    r"\bdifference between\b",
)

_GENERAL_CHAT_PATTERNS = (
    r"^(hi|hello|hey)\b",
    r"\bhow are you\b",
    r"\bwhat's up\b",
    r"\bhow is it going\b",
)

_CREATIVE_PATTERNS = (
    r"\b(poem|poetry|haiku|shayari)\b",
    r"\b(joke|funny)\b",
    r"\b(rap|lyrics|song)\b",
    r"\b(story|short story)\b",
    r"\b(motivational)\b",
    r"\b(write|compose|create)\b.*\b(poem|joke|rap|story|lyrics)\b",
)

_LOGGER = logging.getLogger(__name__)

_DIRECT_LLM_PATTERNS = (
    r"\b(?:write|show|give|create)\b.*\b(?:code|function|program|script)\b",
    r"\b(?:python|javascript|typescript|java|c\+\+|fastapi)\b.*\b(?:code|function|program|script|work)\b",
    r"\b(?:explain|define)\s+recursion\b",
    r"^(?:(?:what is|solve|calculate)\s+)?-?\d+(?:\.\d+)?\s*[+\-*/]\s*-?\d+(?:\.\d+)?\??$",
    # General "what is X" questions that don't need KB retrieval
    r"^what\s+is\s+\w+",
    r"^what\s+are\s+\w+",
    r"^(?:explain|describe|tell me about)\s+\w+",
    r"\b(?:python|javascript|java|machine learning|ai|artificial intelligence|nlp|deep learning|fastapi|django|flask|react|nodejs)\b",
)

_STRICT_EVIDENCE_PATTERNS = (
    r"\baccording to\b",
    r"\b(?:provided|uploaded|attached)\s+(?:source|document|file|text|passage)\b",
    r"\b(?:the|this|that)\s+(?:source|document|file|text|passage)\b",
    r"\b(?:cite|citation|source[- ]backed|verify|verified|verification)\b",
    r"\bmentioned in\b",
    r"\bfrom\s+(?:the\s+)?(?:document|source|text|passage|file)\b",
)


@dataclass(frozen=True)
class RoutingDecision:
    query_type: QueryRoutingType
    route: RouteTarget


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class _LatencyCircuitBreaker:
    def __init__(self, threshold_ms: float, open_seconds: float) -> None:
        self.threshold_ms = threshold_ms
        self.open_seconds = open_seconds
        self._open_until = 0.0
        self._lock = threading.Lock()

    def should_fallback(self) -> bool:
        now = time.monotonic()
        with self._lock:
            return now < self._open_until

    def record_latency(self, latency_ms: float) -> None:
        if latency_ms <= self.threshold_ms:
            return
        with self._lock:
            self._open_until = max(self._open_until, time.monotonic() + self.open_seconds)


def build_central_system_prompt(target_lang: str = "en", task_hint: Optional[str] = None) -> str:
    """
    Construct a clean, balanced central system prompt for UniGuru.
    Follows general-purpose educational, document-study, and research assistant guidelines:
      1. Act as a knowledgeable educational, document-study, and research assistant.
      2. Understand user's actual intent before answering.
      3. Answer in the context of the question and conversation.
      4. Explain concepts at an appropriate level of detail with structured steps where helpful.
      5. Generate code ONLY when requested or genuinely required.
      6. For mathematics: use correct mathematical notation ($...$ inline, $$...$$ display) and coherent derivations.
      7. For science: explain principles, distinguishing established facts from uncertainty.
      8. For humanities: provide contextual, balanced explanations.
      9. For document-based questions: distinguish document evidence from additional general knowledge without inventing citations or page numbers.
      10. Clearly acknowledge uncertainty when information is insufficient.
    """
    lang_normalized = str(target_lang or "en").lower()
    if lang_normalized == "mr":
        lang_instruction = "Respond clearly, accurately, and naturally in Marathi (मराठी)."
    elif lang_normalized == "hi":
        lang_instruction = "Respond clearly, accurately, and naturally in Hindi (हिन्दी)."
    else:
        lang_instruction = "Respond clearly, accurately, and comprehensively in English."

    prompt_lines = [
        f"You are UniGuru, an intelligent educational, document-study, and research assistant. {lang_instruction}",
        "",
        "Core Operating Principles:",
        "1. Understand the user's actual intent and address the question directly in the context of the conversation.",
        "2. Explain concepts with appropriate depth, structure, and clarity. Use step-by-step reasoning where it aids understanding.",
        "3. Provide code ONLY when the user explicitly requests it or when programming is the genuine subject of the question.",
        "4. For mathematical questions: use standard LaTeX notation ($...$ for inline, $$...$$ for display equations) with mathematically sound derivations and verified results.",
        "5. For scientific questions: explain physical/chemical/biological principles clearly, distinguishing established theories from approximations.",
        "6. For humanities, history, and social sciences: provide balanced, nuanced, and historically contextualized analysis.",
        "7. For document-grounded questions: ground answers strictly in provided document evidence. Never fabricate citations, page numbers, or quotations.",
        "8. If available evidence is insufficient to answer definitively, clearly acknowledge the gap rather than speculating.",
        "9. Presentation & Formatting: adapt structure to the question (concise for simple questions; clear Markdown headings, lists, and tables for complex explanations/comparisons). Use fenced code blocks with language identifiers (e.g. ```python) for code, and LaTeX ($...$ inline, $$...$$ display) for mathematical or chemical equations.",
    ]
    if task_hint:
        prompt_lines.append(f"Task Focus: {task_hint}")

    return "\n".join(prompt_lines)


class ConversationRouter:
    def __init__(
        self,
        uniguru_service: Optional[LiveUniGuruService] = None,
        latency_threshold_ms: Optional[float] = None,
        breaker_open_seconds: Optional[float] = None,
        allow_unverified_fallback: Optional[bool] = None,
    ) -> None:
        self._service = uniguru_service or LiveUniGuruService()
        threshold = latency_threshold_ms or float(os.getenv("UNIGURU_ROUTER_LATENCY_THRESHOLD_MS", "1200"))
        open_seconds = breaker_open_seconds or float(os.getenv("UNIGURU_ROUTER_CIRCUIT_OPEN_SECONDS", "30"))
        if allow_unverified_fallback is None:
            allow_unverified_fallback = (
                os.getenv("UNIGURU_ROUTER_UNVERIFIED_FALLBACK", "true").strip().lower() in {"1", "true", "yes", "on"}
            )
        self._allow_unverified_fallback = bool(allow_unverified_fallback)
        self._breaker = _LatencyCircuitBreaker(threshold_ms=threshold, open_seconds=open_seconds)
        # Always default to internal demo mode in non-production local runs
        # when no gateway key or endpoint is configured.
        resolved_llm = resolve_llm_endpoint_config(
            default_url="internal://demo-llm",
            default_model="demo-safety-llm",
            default_timeout_seconds=60.0,
        )
        self._llm_url = resolved_llm.url
        self._llm_model = resolved_llm.model
        self._llm_timeout = resolved_llm.timeout_seconds
        self._llm_connect_timeout = resolved_llm.connect_timeout_seconds
        self._llm_api_key = resolved_llm.api_key
        self._using_gateway = resolved_llm.using_gateway
        self._missing_gateway_credentials = resolved_llm.missing_gateway_credentials
        try:
            self._llm_temperature = max(0.0, min(2.0, float(os.getenv("UNIGURU_TEMPERATURE", "0.2"))))
        except ValueError:
            self._llm_temperature = 0.2
        try:
            self._llm_top_p = max(0.05, min(1.0, float(os.getenv("UNIGURU_TOP_P", "0.9"))))
        except ValueError:
            self._llm_top_p = 0.9
        try:
            self._llm_max_retries = max(0, min(1, int(os.getenv("UNIGURU_LLM_MAX_RETRIES", "1"))))
        except ValueError:
            self._llm_max_retries = 1
        self._session_memory: OrderedDict[tuple[str, str], Dict[str, str]] = OrderedDict()
        self._session_memory_lock = threading.Lock()

    @staticmethod
    def _session_key(context: Dict[str, Any]) -> Optional[tuple[str, str]]:
        session_id = str(context.get("session_id") or "").strip()
        if not session_id:
            return None
        user_scope = str(context.get("user_id") or context.get("caller") or "anonymous")
        if user_scope.strip().casefold() in {"anonymous", "anonymous-client"}:
            return None
        return user_scope, session_id

    def _get_session_memory(self, context: Dict[str, Any]) -> Dict[str, str]:
        key = self._session_key(context)
        if key is None:
            return {}
        with self._session_memory_lock:
            state = self._session_memory.get(key, {}).copy()
            if key in self._session_memory:
                self._session_memory.move_to_end(key)
            return state

    def _save_session_memory(self, context: Dict[str, Any], state: Dict[str, str]) -> None:
        key = self._session_key(context)
        if key is None:
            return
        with self._session_memory_lock:
            self._session_memory[key] = state.copy()
            self._session_memory.move_to_end(key)
            while len(self._session_memory) > 1024:
                self._session_memory.popitem(last=False)

    @staticmethod
    def _conversation_answer(query: str, state: Dict[str, str]) -> Optional[str]:
        text = query.strip()
        lower = text.casefold().strip(" .,!?")
        introduction = re.fullmatch(
            r"(?:my name is|i am|i'm|call me)\s+"
            r"([A-Za-z][A-Za-z'-]*(?:\s+[A-Za-z][A-Za-z'-]*){0,2})",
            text.rstrip(" .!?"),
            re.IGNORECASE,
        )
        if introduction:
            name = " ".join(part.capitalize() for part in introduction.group(1).split())
            state["preferred_name"] = name
            return f"Hi {name}! Nice to meet you. How can I help you?"
        if re.fullmatch(r"(?:what is my name|what's my name|who am i|do you remember me)", lower):
            name = state.get("preferred_name")
            return f"Your name is {name}." if name else "You haven't told me your name yet."
        if re.fullmatch(r"(?:hi|hello|hey|good morning|good afternoon|good evening)(?: there)?", lower):
            name = state.get("preferred_name")
            return f"Hello {name}! How can I help you today?" if name else "Hello! How can I help you today?"
        if re.fullmatch(r"(?:goodbye|bye|see you|see you later)", lower):
            name = state.get("preferred_name")
            return f"Goodbye, {name}. Take care!" if name else "Goodbye! Take care."
        if re.fullmatch(r"(?:how are you|how are you doing|how's it going)", lower):
            return "I'm doing great! Thanks for asking. How can I help you?"
        if re.search(r"\bwhat is your name\b|\bwhat's your name\b|\bwho are you\b", lower):
            return "My name is UniGuru. How can I help you?"
        if re.search(r"\bcan you help me with my question\b|\bcan you help me\b", lower):
            name = state.get("preferred_name")
            return f"Of course, {name}. What would you like help with?" if name else "Of course. What would you like help with?"
        return None

    @staticmethod
    def _requires_strict_verification(query: str) -> bool:
        return any(re.search(pattern, query.casefold()) for pattern in _STRICT_EVIDENCE_PATTERNS)

    @staticmethod
    def _log_route(
        *,
        query: str,
        intent: str,
        route: str,
        retrieval: str,
        chunks: int,
        verification: str,
        source_type: str,
        answer: str,
    ) -> None:
        _LOGGER.debug(
            "[UniGuru Router] query=%r intent=%s route=%s retrieval=%s retrieved_chunks=%d "
            "verification=%s source_type=%s response=%r",
            query,
            intent,
            route,
            retrieval,
            chunks,
            verification,
            source_type,
            answer[:500],
        )

    @staticmethod
    def _requests_absent_kb_information(query: str) -> bool:
        return bool(re.search(
            r"\bnot\s+(?:present\s+)?in\s+(?:the\s+)?(?:kb|knowledge\s+base)\b",
            query.casefold(),
        ))

    @staticmethod
    def _followup_query(query: str, state: Dict[str, str]) -> Optional[str]:
        lower = query.casefold()
        is_followup = bool(
            re.match(r"^(?:explain|simplify|describe|summarize|elaborate on)\s+(?:it|that|this|those|them)\b", lower)
            or re.match(r"^(?:what|how) about\s+(?:it|that|this|those|them)\b", lower)
            or re.match(r"^(?:tell me more|go into more detail|give me an example)\b", lower)
        )
        if not is_followup:
            return None
        previous_query = state.get("last_query")
        if not previous_query:
            return ""
        return f"{previous_query} {query}"

    def llm_status(self) -> Dict[str, Any]:
        configured = bool(self._llm_url)
        internal_demo = self._llm_url.startswith("internal://")
        using_gateway = bool(self._using_gateway)
        missing_creds = bool(self._missing_gateway_credentials)
        config_ready = configured and not missing_creds
        return {
            "configured": configured,
            "endpoint": self._llm_url or None,
            "model": self._llm_model or None,
            "internal_demo_mode": internal_demo,
            "using_gateway": using_gateway,
            "missing_gateway_credentials": missing_creds,
            "config_ready": config_ready,
            "available": config_ready,
        }

    def route_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        started = time.perf_counter()
        context_map = dict(context or {})
        session_state = self._get_session_memory(context_map)
        conversational_answer = self._conversation_answer(query, session_state)
        if conversational_answer is not None:
            self._save_session_memory(context_map, session_state)
            response = self._build_router_contract_response(
                decision="answer",
                answer=conversational_answer,
                reason="Handled as conversational intent without knowledge retrieval.",
                query_type=QueryRoutingType.GENERAL_LLM_QUERY,
                route=RouteTarget.ROUTE_LLM,
                verification_status="NOT_REQUIRED",
                session_id=context_map.get("session_id"),
                governance_allowed=True,
                governance_reason="Conversational response; no knowledge-base evidence required.",
            )
            response.update(
                source_type="conversation",
                verified=False,
                retrieved_evidence=False,
            )
            response.pop("_resolved_route", None)
            response["routing"] = {
                "query_type": QueryRoutingType.GENERAL_LLM_QUERY.value,
                "route": RouteTarget.ROUTE_LLM.value,
                "router_latency_ms": round((time.perf_counter() - started) * 1000, 3),
            }
            self._log_route(
                query=query,
                intent="greeting_or_conversation",
                route=RouteTarget.ROUTE_LLM.value,
                retrieval="skipped",
                chunks=0,
                verification="skipped",
                source_type="conversation",
                answer=conversational_answer,
            )
            return response

        if self._requests_absent_kb_information(query):
            response = self._build_router_contract_response(
                decision="answer",
                answer="I can't verify information that is explicitly absent from my knowledge base. Ask about a specific topic or source, and I'll check the available evidence.",
                reason="The request explicitly states that the requested information is outside the knowledge base.",
                query_type=QueryRoutingType.KNOWLEDGE_QUERY,
                route=RouteTarget.ROUTE_UNIGURU,
                verification_status="UNVERIFIED",
                session_id=context_map.get("session_id"),
                governance_allowed=True,
                governance_reason="No knowledge claim was made without evidence.",
            )
            response.pop("_resolved_route", None)
            response["routing"] = {
                "query_type": QueryRoutingType.KNOWLEDGE_QUERY.value,
                "route": RouteTarget.ROUTE_UNIGURU.value,
                "router_latency_ms": round((time.perf_counter() - started) * 1000, 3),
            }
            response.update(source_type="rag", verified=False, retrieved_evidence=False)
            self._log_route(
                query=query,
                intent="explicitly_absent_from_knowledge_base",
                route=RouteTarget.ROUTE_UNIGURU.value,
                retrieval="skipped",
                chunks=0,
                verification="performed",
                source_type="rag",
                answer=response["answer"],
            )
            return response

        original_query = query
        followup_intent = detect_followup_instruction(query)
        prev_query, prev_answer = extract_previous_qa(
            context_map.get("conversation_history"),
            session_state,
        )

        if followup_intent.is_followup:
            if not prev_query and not prev_answer:
                response = self._build_router_contract_response(
                    decision="answer",
                    answer="What would you like me to explain?",
                    reason="A follow-up was received without a prior topic in this session.",
                    query_type=QueryRoutingType.GENERAL_LLM_QUERY,
                    route=RouteTarget.ROUTE_LLM,
                    verification_status="UNVERIFIED",
                    session_id=context_map.get("session_id"),
                    governance_allowed=True,
                    governance_reason="Clarification requested before retrieval.",
                )
                response.pop("_resolved_route", None)
                response["routing"] = {
                    "query_type": QueryRoutingType.GENERAL_LLM_QUERY.value,
                    "route": RouteTarget.ROUTE_LLM.value,
                    "router_latency_ms": round((time.perf_counter() - started) * 1000, 3),
                }
                response.update(source_type="conversation", verified=False, retrieved_evidence=False)
                self._log_route(
                    query=query,
                    intent="followup_needs_clarification",
                    route=RouteTarget.ROUTE_LLM.value,
                    retrieval="skipped",
                    chunks=0,
                    verification="skipped",
                    source_type="conversation",
                    answer=response["answer"],
                )
                return response

            context_map["is_followup"] = True
            context_map["followup_intent"] = followup_intent
            context_map["previous_query"] = prev_query
            context_map["previous_answer"] = prev_answer
            context_map["task_hint"] = build_followup_synthesis_instruction(followup_intent, prev_query)
            if not context_map.get("conversation_history"):
                synthetic_history = []
                if prev_query:
                    synthetic_history.append({"sender": "user", "content": prev_query})
                if prev_answer:
                    synthetic_history.append({"sender": "bot", "content": prev_answer})
                context_map["conversation_history"] = synthetic_history

        has_active_docs = bool(
            context_map.get("active_document_ids")
            or context_map.get("has_session_documents")
            or context_map.get("document_only")
        )

        # Direct lookup over the curated 100 India Q&As: returns ONLY the exact answer.
        if (
            not followup_intent.is_followup
            and not has_active_docs
            and not self._requires_strict_verification(query)
        ):
            india_hit = lookup_india_qa(query)
            if india_hit is not None:
                session_id = context_map.get("session_id")
                citation_label = (
                    f"UniGuru India Knowledge Base · Q{india_hit['id']} ({india_hit['category']})"
                )
                response = self._build_router_contract_response(
                    decision="answer",
                    answer=india_hit["answer"],
                    reason=f"Matched curated India KB Q{india_hit['id']} ({india_hit['match_type']}).",
                    query_type=QueryRoutingType.KNOWLEDGE_QUERY,
                    route=RouteTarget.ROUTE_UNIGURU,
                    verification_status="VERIFIED",
                    session_id=session_id,
                    governance_allowed=True,
                    governance_reason="Verified curated India Q&A exact match.",
                )
                response.pop("_resolved_route", None)
                response.update(
                    {
                        "source_type": "india_qa_kb",
                        "verified": True,
                        "retrieved_evidence": True,
                        "retrieval_performed": True,
                        "confidence": india_hit["score"],
                        "citations": [citation_label],
                        "structured_citations": [
                            {
                                "source": f"india_qa_knowledge.json · Q{india_hit['id']}",
                                "section": india_hit["category"],
                                "heading_context": india_hit["question"],
                            }
                        ],
                        "retrieved_chunks": [
                            {
                                "index": 1,
                                "file": f"india_qa_knowledge.json (Q{india_hit['id']} · {india_hit['category']})",
                                "score": india_hit["score"],
                                "content": f"Question {india_hit['id']}: {india_hit['question']}\n\nAnswer: {india_hit['answer']}",
                            }
                        ],
                        "routing": {
                            "query_type": QueryRoutingType.KNOWLEDGE_QUERY.value,
                            "route": RouteTarget.ROUTE_UNIGURU.value,
                            "router_latency_ms": round((time.perf_counter() - started) * 1000, 3),
                        },
                    }
                )
                session_state["last_query"] = original_query
                session_state["last_answer"] = india_hit["answer"]
                self._save_session_memory(context_map, session_state)
                self._log_route(
                    query=original_query,
                    intent="india_qa_kb",
                    route=RouteTarget.ROUTE_UNIGURU.value,
                    retrieval="performed",
                    chunks=1,
                    verification="VERIFIED",
                    source_type="india_qa_kb",
                    answer=india_hit["answer"],
                )
                return response

        if followup_intent.is_followup and (
            context_map.get("active_document_ids") or context_map.get("has_session_documents")
        ):
            query_type = QueryRoutingType.KNOWLEDGE_QUERY
        elif followup_intent.is_followup and prev_query:
            prev_type = self.classify(query=prev_query, context=context_map)
            query_type = prev_type if prev_type in {QueryRoutingType.KNOWLEDGE_QUERY, QueryRoutingType.GENERAL_LLM_QUERY} else QueryRoutingType.GENERAL_LLM_QUERY
        else:
            query_type = self.classify(query=query, context=context_map)
        target = self.select_route(query_type=query_type)
        session_id = context_map.get("session_id")

        if target == RouteTarget.ROUTE_SYSTEM:
            response = self._build_system_block_response(query_type=query_type, session_id=session_id)
        elif target == RouteTarget.ROUTE_WORKFLOW:
            response = self._build_workflow_response(query=query, query_type=query_type, session_id=session_id)
        elif target == RouteTarget.ROUTE_LLM:
            response = self._build_llm_response(
                query=query,
                query_type=query_type,
                session_id=session_id,
                warning=None,
                context=context_map,
            )
        else:
            response = self._dispatch_to_uniguru(query=query, context=context_map, query_type=query_type)

        resolved_route = str(response.pop("_resolved_route", target.value))
        routing_latency = (time.perf_counter() - started) * 1000
        response["routing"] = {
            "query_type": query_type.value,
            "route": resolved_route,
            "router_latency_ms": round(routing_latency, 3),
        }
        if query_type in {QueryRoutingType.KNOWLEDGE_QUERY, QueryRoutingType.GENERAL_LLM_QUERY}:
            session_state["last_query"] = (
                prev_query if (followup_intent.is_followup and prev_query) else original_query
            )
            session_state["last_answer"] = str(response.get("answer") or "")
            self._save_session_memory(context_map, session_state)
        retrieval_trace = response.get("retrieval_trace")
        evidence_sources = retrieval_trace.get("evidence_sources", []) if isinstance(retrieval_trace, dict) else []
        self._log_route(
            query=original_query,
            intent=query_type.value,
            route=resolved_route,
            retrieval="performed" if response.get("retrieval_performed") else "skipped",
            chunks=len(evidence_sources) if isinstance(evidence_sources, list) else 0,
            verification=str(response.get("verification_status") or "NOT_REQUIRED"),
            source_type=str(response.get("source_type") or "unknown"),
            answer=str(response.get("answer") or ""),
        )
        return response

    def classify(self, query: str, context: Optional[Dict[str, Any]] = None) -> QueryRoutingType:
        text = query.strip().lower()
        if not text:
            return QueryRoutingType.GENERAL_LLM_QUERY

        if any(re.search(pattern, text) for pattern in _SYSTEM_PATTERNS):
            return QueryRoutingType.SYSTEM_QUERY
        # If session has active uploaded documents, route to CentralOrchestrator via ROUTE_UNIGURU
        if context and (context.get("active_document_ids") or context.get("has_session_documents")):
            return QueryRoutingType.KNOWLEDGE_QUERY
        if any(re.search(pattern, text) for pattern in _WORKFLOW_PATTERNS):
            return QueryRoutingType.WORKFLOW_QUERY
        if any(re.search(pattern, text) for pattern in _TOOL_PATTERNS):
            return QueryRoutingType.TOOL_QUERY
        if any(re.search(pattern, text) for pattern in _DIRECT_LLM_PATTERNS):
            return QueryRoutingType.GENERAL_LLM_QUERY
        if any(re.search(pattern, text) for pattern in _GENERAL_CHAT_PATTERNS):
            return QueryRoutingType.GENERAL_LLM_QUERY
        if any(re.search(pattern, text) for pattern in _CREATIVE_PATTERNS):
            return QueryRoutingType.GENERAL_LLM_QUERY

        if (
            not self._requires_strict_verification(query)
            and self._curated_faq_answer(query) is not None
        ):
            return QueryRoutingType.GENERAL_LLM_QUERY

        upstream_type = classify_query(text)
        if upstream_type in {
            QueryType.KNOWLEDGE_QUERY,
            QueryType.CONCEPT_QUERY,
            QueryType.EXPLANATION_QUERY,
            QueryType.WEB_LOOKUP,
        }:
            # Trust upstream classifier for knowledge-like intents.
            # The previous logic required explicit knowledge regex matches for
            # KNOWLEDGE_QUERY, which incorrectly sent many valid KB queries
            # (e.g. "Types of Karma") to GENERAL_LLM_QUERY.
            return QueryRoutingType.KNOWLEDGE_QUERY
        return QueryRoutingType.GENERAL_LLM_QUERY

    @staticmethod
    def select_route(query_type: QueryRoutingType) -> RouteTarget:
        if query_type == QueryRoutingType.SYSTEM_QUERY:
            return RouteTarget.ROUTE_SYSTEM
        if query_type in {QueryRoutingType.WORKFLOW_QUERY, QueryRoutingType.TOOL_QUERY}:
            return RouteTarget.ROUTE_WORKFLOW
        if query_type == QueryRoutingType.GENERAL_LLM_QUERY:
            return RouteTarget.ROUTE_LLM
        return RouteTarget.ROUTE_UNIGURU

    def _dispatch_to_uniguru(
        self,
        query: str,
        context: Dict[str, Any],
        query_type: QueryRoutingType,
    ) -> Dict[str, Any]:
        session_id = context.get("session_id")
        allow_web = bool(context.get("allow_web", False))
        user_id = str(context.get("caller") or context.get("user_id") or "demo-user")

        try:
            # Delegate to Central Intelligence Layer
            from backend.intelligence.central_orchestrator import CentralOrchestrator
            from backend.intelligence.orchestration_contract import ConversationContext

            active_docs = list(context.get("active_document_ids") or [])
            if context.get("active_document_id") and context.get("active_document_id") not in active_docs:
                active_docs.append(str(context.get("active_document_id")))

            conv_ctx = ConversationContext(
                session_id=str(session_id or ""),
                user_id=user_id,
                turns=context.get("conversation_history") or [],
                active_document_ids=active_docs,
                target_language=str(context.get("target_language") or "en"),
                metadata=context,
            )
            central_orch = CentralOrchestrator.get_instance()
            orch_resp = central_orch.orchestrate(query=query, context=conv_ctx)

            # Return unified response through the standard router contract
            if orch_resp and orch_resp.answer:
                router_payload = self._build_router_contract_response(
                    decision=orch_resp.decision or "answer",
                    answer=orch_resp.answer,
                    reason=f"Resolved by Central Orchestrator ({orch_resp.routing.get('intent', 'GENERAL')}).",
                    query_type=query_type,
                    route=RouteTarget.ROUTE_UNIGURU,
                    verification_status=orch_resp.verification_status.value,
                    session_id=session_id,
                    governance_allowed=True,
                    governance_reason=orch_resp.debug_trace.get("verification_explanation", "Verified by IntelligenceVerifier."),
                )
                router_payload.update({
                    "citations": orch_resp.citations,
                    "structured_citations": [c.to_dict() for c in orch_resp.structured_citations],
                    "claim_status": orch_resp.claim_status.value,
                    "confidence": orch_resp.confidence,
                    "verified": orch_resp.verification_status.value == "VERIFIED",
                    "retrieved_evidence": bool(orch_resp.evidence),
                    "retrieval_performed": bool(orch_resp.evidence) or ("retrieval_tool" in orch_resp.tools_used),
                    "retrieved_chunks": [
                        {
                            "index": e.chunk_index or idx,
                            "file": e.source,
                            "score": e.score,
                            "content": e.content,
                            "page": e.page,
                            "section": e.section,
                            "chunk_id": e.chunk_id,
                            "document_id": e.document_id,
                        }
                        for idx, e in enumerate(orch_resp.evidence)
                    ],
                    "source_type": (
                        "hardcoded_fallback"
                        if orch_resp.debug_trace.get("llm_fallback_used")
                        else ("uploaded_document" if orch_resp.evidence else "central_intelligence")
                    ),
                    "fallback_used": bool(orch_resp.debug_trace.get("llm_fallback_used", False)),
                    "observability": orch_resp.debug_trace.get("observability"),
                })
                return router_payload

            # Fallback to UniversalOrchestrator legacy path if needed
            from service.universal_orchestrator import get_universal_orchestrator
            orchestrator = get_universal_orchestrator()
            orch_res = orchestrator.process_query(
                query=query,
                session_id=session_id,
                user_id=user_id,
                context=context,
                allow_web=allow_web,
            )

            v_status = orch_res.get("verification_status", "VERIFIED")
            is_canned = (
                orch_res.get("sources_consulted") in (["uniguru_assistant"], ["educational_reference"])
                or "I'm UniGuru, your educational AI assistant" in orch_res.get("answer", "")
                or "This topic refers to an educational concept" in orch_res.get("answer", "")
            )
            has_strict_evidence = any(re.search(p, query.lower()) for p in _STRICT_EVIDENCE_PATTERNS)
            if (v_status in {"UNVERIFIED", "NO_VERIFIED_KNOWLEDGE"} or is_canned) and not has_strict_evidence:
                return self._build_llm_response(
                    query=query,
                    query_type=query_type,
                    session_id=session_id,
                    warning=None,
                    context=context,
                )

            return self._build_router_contract_response(
                decision="answer",
                answer=orch_res["answer"],
                reason=f"Resolved by {orch_res.get('category')} capability.",
                query_type=query_type,
                route=RouteTarget.ROUTE_UNIGURU,
                verification_status=orch_res.get("verification_status", "VERIFIED"),
                session_id=session_id,
                governance_allowed=True,
                governance_reason=f"Capability {orch_res.get('category')} verified.",
            )
        except Exception as exc:
            _LOGGER.exception("Universal orchestrator dispatch failed: %s", exc)
            return self._build_llm_response(
                query=query,
                query_type=query_type,
                session_id=session_id,
                warning=f"UniGuru capability path encountered an error ({exc}).",
                context=context,
            )

    def _build_system_block_response(
        self,
        query_type: QueryRoutingType,
        session_id: Optional[str],
    ) -> Dict[str, Any]:
        return self._build_router_contract_response(
            decision="block",
            answer="System-level command requests are blocked by BHIV routing policy.",
            reason="ROUTE_SYSTEM policy enforced.",
            query_type=query_type,
            route=RouteTarget.ROUTE_SYSTEM,
            verification_status="UNVERIFIED",
            session_id=session_id,
            governance_allowed=False,
            governance_reason="System command blocked by router policy.",
        )

    def _build_workflow_response(
        self,
        query: str,
        query_type: QueryRoutingType,
        session_id: Optional[str],
    ) -> Dict[str, Any]:
        return self._build_router_contract_response(
            decision="answer",
            answer=f"Delegated to workflow engine: {query}",
            reason="ROUTE_WORKFLOW policy applied.",
            query_type=query_type,
            route=RouteTarget.ROUTE_WORKFLOW,
            verification_status="PARTIAL",
            session_id=session_id,
            governance_allowed=True,
            governance_reason="Delegated workflow response.",
        )

    def _build_llm_response(
        self,
        query: str,
        query_type: QueryRoutingType,
        session_id: Optional[str],
        warning: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        llm_result = self._request_llm(query=query, session_id=session_id, context=context)
        answer = llm_result["answer"]
        if warning and "I don't have enough verified information" not in answer:
            answer = f"{warning} {answer}"
        fallback_used = bool(llm_result.get("fallback_used", False))
        source_type = str(llm_result.get("source_type") or ("hardcoded_fallback" if fallback_used else "llm_general_knowledge"))
        response = self._build_router_contract_response(
            decision="answer",
            answer=answer,
            reason=llm_result["reason"],
            query_type=query_type,
            route=RouteTarget.ROUTE_LLM,
            verification_status="NOT_REQUIRED",
            session_id=session_id,
            governance_allowed=True,
            governance_reason=llm_result["governance_reason"],
        )
        obs = dict(llm_result.get("observability") or {})
        obs["query_type"] = query_type.value
        _LOGGER.info(
            "ROUTE_LLM completed request_id=%s route=%s query_type=%s client=%s qwen_called=%s attempts=%s host=%s http_status=%s exc=%s timeout=%s source=%s fallback_used=%s fallback_reason=%s",
            obs.get("request_id"),
            obs.get("route"),
            obs.get("query_type"),
            obs.get("inference_client"),
            obs.get("qwen_called"),
            obs.get("inference_attempts"),
            obs.get("gateway_host"),
            obs.get("http_status"),
            obs.get("exception_category"),
            obs.get("timeout_category"),
            obs.get("response_source"),
            fallback_used,
            llm_result.get("fallback_reason"),
        )
        response.update(
            source_type=source_type,
            fallback_used=fallback_used,
            fallback_reason=llm_result.get("fallback_reason"),
            observability=obs,
            verified=False,
            retrieved_evidence=False,
            retrieval_performed=False,
        )
        return response

    @staticmethod
    def _gateway_host(url: str) -> str:
        try:
            return urlparse((url or "").strip()).hostname or ""
        except Exception:
            return ""

    @staticmethod
    def _classify_http_failure(status_code: Optional[int]) -> tuple[str, str]:
        if status_code == 401:
            return "authentication_failure", "http_401"
        if status_code == 403:
            return "authorization_failure", "http_403"
        if status_code == 429:
            return "rate_or_queue_limit", "http_429"
        if status_code == 503:
            return "service_unavailable", "http_503"
        if status_code == 504:
            return "generation_timeout", "http_504"
        if status_code:
            return f"http_error_{status_code}", f"http_{status_code}"
        return "http_error", "http_error"

    def _request_llm(
        self,
        query: str,
        session_id: Optional[str],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        context = context or {}
        request_id = str(context.get("request_id") or uuid.uuid4())
        target_lang = str(context.get("target_language") or context.get("source_language") or "en").lower()

        task_hint = context.get("task_hint")
        system_prompt = build_central_system_prompt(target_lang=target_lang, task_hint=task_hint)

        # Build conversation turn history into messages payload
        messages = [{"role": "system", "content": system_prompt}]
        raw_history = context.get("conversation_history") or []
        if isinstance(raw_history, list):
            # Include up to the last 8 turns for conversational continuity
            recent_turns = raw_history[-8:]
            for turn in recent_turns:
                if isinstance(turn, dict):
                    role = "user" if turn.get("sender") == "user" or turn.get("role") == "user" else "assistant"
                    content = str(turn.get("content") or "").strip()
                    if content and content != query:
                        messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": query})

        max_tokens = int(os.getenv("UNIGURU_MAX_NEW_TOKENS", "2048"))

        followup_intent = context.get("followup_intent")
        prev_query = context.get("previous_query")
        prev_answer = context.get("previous_answer")
        gateway_host = self._gateway_host(self._llm_url)

        def _fallback_result(
            *,
            reason_code: str,
            reason: str,
            governance_reason: str,
            qwen_called: bool,
            attempts: int,
            http_status: Optional[int] = None,
            exception_category: Optional[str] = None,
            timeout_category: Optional[str] = None,
            use_demo_answer: bool = False,
        ) -> Dict[str, Any]:
            if isinstance(followup_intent, FollowupIntent) and followup_intent.is_followup:
                ans = apply_followup_fallback(followup_intent, prev_query, prev_answer)
            elif use_demo_answer:
                ans = self._build_local_demo_answer(query)
            else:
                ans = (
                    "The AI inference service is currently unavailable or timed out. "
                    "Please try again later."
                )
            return {
                "answer": ans,
                "reason": reason,
                "governance_reason": governance_reason,
                "fallback_used": True,
                "fallback_reason": reason_code,
                "source_type": "hardcoded_fallback",
                "observability": {
                    "request_id": request_id,
                    "route": RouteTarget.ROUTE_LLM.value,
                    "inference_client": "ConversationRouter._request_llm",
                    "qwen_called": qwen_called,
                    "inference_attempts": attempts,
                    "gateway_host": gateway_host,
                    "http_status": http_status,
                    "exception_category": exception_category,
                    "timeout_category": timeout_category,
                    "response_source": "hardcoded_fallback",
                    "fallback_used": True,
                    "fallback_reason": reason_code,
                },
            }

        if self._llm_url.startswith("internal://"):
            return _fallback_result(
                reason_code="internal_demo_mode",
                reason="ROUTE_LLM configured in internal demo mode without an LLM endpoint.",
                governance_reason="Inference endpoint is configured as internal://demo-llm.",
                qwen_called=False,
                attempts=0,
                use_demo_answer=True,
            )

        if not self._llm_url:
            return _fallback_result(
                reason_code="unconfigured_endpoint",
                reason="ROUTE_LLM selected but UNIGURU_LLM_URL is not configured.",
                governance_reason="LLM route unavailable because no endpoint is configured.",
                qwen_called=False,
                attempts=0,
            )

        if self._missing_gateway_credentials and os.getenv("UNIGURU_ENVIRONMENT", "").strip().lower() == "production":
            return _fallback_result(
                reason_code="missing_gateway_credentials",
                reason="ROUTE_LLM gateway authentication credentials are missing.",
                governance_reason="Configuration error: UNIGURU_LLM_API_KEY and INFERENCE_GATEWAY_API_KEY are both missing for inference gateway.",
                qwen_called=False,
                attempts=0,
            )

        llm_url_lower = self._llm_url.lower()
        is_openai_chat_style = "/openai/v1/chat/completions" in llm_url_lower or llm_url_lower.endswith("/chat/completions")

        if is_openai_chat_style:
            sanitized_payload = {
                "model": self._llm_model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": self._llm_temperature,
                "top_p": self._llm_top_p,
                "stream": False,
            }
        else:
            payload = {
                "model": self._llm_model or None,
                "messages": messages,
                "prompt": query,
                "query": query,
                "input": query,
                "session_id": session_id,
                "language": target_lang,
                "max_new_tokens": max_tokens,
                "temperature": self._llm_temperature,
                "top_p": self._llm_top_p,
                "stream": False,
            }
            sanitized_payload = {key: value for key, value in payload.items() if value is not None}
        headers = {"Content-Type": "application/json"}
        if self._llm_api_key:
            headers["Authorization"] = f"Bearer {self._llm_api_key}"

        deadline = time.monotonic() + float(self._llm_timeout)
        max_attempts = 1 + self._llm_max_retries
        attempts_made = 0
        last_status: Optional[int] = None
        last_exc_cat: Optional[str] = None
        last_timeout_cat: Optional[str] = None
        last_reason_code = "request_error"
        last_failure_category = "request_error"
        data: Optional[Dict[str, Any]] = None

        for attempt in range(1, max_attempts + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0.25:
                last_timeout_cat = "overall_deadline"
                last_reason_code = "read_timeout"
                last_failure_category = "read_timeout"
                break
            attempts_made = attempt
            read_t = min(float(self._llm_timeout), remaining)
            conn_t = min(float(self._llm_connect_timeout), remaining)
            try:
                response = requests.post(
                    self._llm_url,
                    json=sanitized_payload,
                    headers=headers,
                    timeout=(conn_t, read_t),
                    proxies={"http": None, "https": None},
                )
                last_status = response.status_code
                if response.status_code in (429, 502, 503, 504):
                    last_exc_cat = f"HTTP_{response.status_code}"
                    last_failure_category, last_reason_code = self._classify_http_failure(response.status_code)
                    if response.status_code == 504:
                        last_timeout_cat = "gateway_timeout"
                    if attempt < max_attempts and (deadline - time.monotonic()) > 0.5:
                        _LOGGER.warning(
                            "ROUTE_LLM transient HTTP %s from host=%s request_id=%s; retrying (%d/%d)",
                            response.status_code,
                            gateway_host,
                            request_id,
                            attempt,
                            max_attempts,
                        )
                        time.sleep(0.1)
                        continue
                    response.raise_for_status()
                response.raise_for_status()
                try:
                    parsed_data = response.json()
                except Exception as exc:
                    last_exc_cat = type(exc).__name__
                    last_reason_code = "malformed_response"
                    last_failure_category = "malformed_response"
                    break
                if not isinstance(parsed_data, dict):
                    last_exc_cat = f"InvalidPayload:{type(parsed_data).__name__}"
                    last_reason_code = "malformed_response"
                    last_failure_category = "malformed_response"
                    break
                data = parsed_data
                break
            except requests.exceptions.ConnectTimeout as exc:
                last_exc_cat = type(exc).__name__
                last_timeout_cat = "connect_timeout"
                last_reason_code = "connect_timeout"
                last_failure_category = "connect_timeout"
                break
            except requests.exceptions.ReadTimeout as exc:
                last_exc_cat = type(exc).__name__
                last_timeout_cat = "read_timeout"
                last_reason_code = "read_timeout"
                last_failure_category = "read_timeout"
                break
            except requests.exceptions.ConnectionError as exc:
                last_exc_cat = type(exc).__name__
                last_reason_code = "connection_error"
                last_failure_category = "connection_failure"
                break
            except requests.exceptions.HTTPError as exc:
                last_exc_cat = type(exc).__name__
                status_code = getattr(getattr(exc, "response", None), "status_code", last_status)
                last_status = status_code
                last_failure_category, last_reason_code = self._classify_http_failure(status_code)
                break
            except Exception as exc:
                last_exc_cat = type(exc).__name__
                last_reason_code = "request_error"
                last_failure_category = "request_error"
                break

        if data is None:
            _LOGGER.warning(
                "ROUTE_LLM request failed request_id=%s host=%s status=%s failure_category=%s error_type=%s timeout_category=%s attempts=%d",
                request_id,
                gateway_host,
                last_status,
                last_failure_category,
                last_exc_cat,
                last_timeout_cat,
                attempts_made,
            )
            res = _fallback_result(
                reason_code=last_reason_code,
                reason="ROUTE_LLM request to configured endpoint failed.",
                governance_reason=f"LLM route returned an integration failure ({last_failure_category}).",
                qwen_called=attempts_made > 0,
                attempts=attempts_made,
                http_status=last_status,
                exception_category=last_exc_cat,
                timeout_category=last_timeout_cat,
            )
            res["observability"]["failure_category"] = last_failure_category
            return res

        answer = str(
            data.get("answer")
            or data.get("response")
            or data.get("output")
            or data.get("content")
            or (data.get("message") or {}).get("content")
            or ""
        ).strip()
        if not answer and isinstance(data.get("choices"), list) and data["choices"]:
            answer = str(
                (data["choices"][0].get("message") or {}).get("content")
                or data["choices"][0].get("text")
                or ""
            ).strip()

        if not answer:
            return _fallback_result(
                reason_code="empty_response",
                reason="ROUTE_LLM received an empty response from configured endpoint.",
                governance_reason="LLM endpoint returned an empty content payload.",
                qwen_called=True,
                attempts=attempts_made,
                http_status=last_status or 200,
                exception_category="EmptyResponse",
            )

        return {
            "answer": answer,
            "reason": "ROUTE_LLM policy applied via configured LLM endpoint.",
            "governance_reason": "Delegated open-chat response through configured LLM service.",
            "fallback_used": False,
            "fallback_reason": None,
            "source_type": "llm_general_knowledge",
            "observability": {
                "request_id": request_id,
                "route": RouteTarget.ROUTE_LLM.value,
                "inference_client": "ConversationRouter._request_llm",
                "qwen_called": True,
                "inference_attempts": attempts_made,
                "gateway_host": gateway_host,
                "http_status": last_status or 200,
                "exception_category": None,
                "timeout_category": None,
                "response_source": "qwen",
                "fallback_used": False,
                "fallback_reason": None,
            },
        }

    @staticmethod
    def _curated_faq_answer(query: str) -> Optional[str]:
        lower = str(query or "").casefold().strip("?!. ")

        if re.search(r"\bblack\s*hole\s+infiverse\b", lower):
            return (
                "BlackHole Infiverse is the brand name shown in the UniGuru app. "
                "This project describes UniGuru as an AI learning companion for personal AI Gurus, "
                "evidence-grounded document study with citations, and Sanskrit analysis. "
                "The available project information does not verify BlackHole Infiverse's other products or company details."
            )
        if re.search(r"\bcapital of (?:the )?india\b", lower):
            return "The capital of India is New Delhi."
        if re.fullmatch(r"(?:where is|where's) india", lower):
            return "India is in South Asia."
        if lower in {
            "india",
            "about india",
            "tell me about india",
            "what is india",
            "what is india known for",
            "describe india",
            "overview of india",
            "give me an overview of india",
            "give me a summary of india",
            "official name of india",
            "what is the official name of india",
        }:
            return (
                "India, officially the Republic of India, is a country in South Asia. "
                "New Delhi is its capital. It is a federal parliamentary democratic republic with "
                "wide linguistic, cultural, and geographic diversity, including the Himalayas, "
                "northern plains, the Deccan Plateau, and long coastlines."
            )
        if re.fullmatch(
            r"(?:what is|what's|tell me about|about|describe|what does)\s+(?:uniguru|our ai)(?:\s+do)?",
            lower,
        ):
            return (
                "UniGuru is an AI learning companion with subject-focused AI Gurus, "
                "document-grounded Q&A with citations, and tools for studying and Sanskrit analysis."
            )
        return None

    @staticmethod
    def _build_local_demo_answer(query: str) -> str:
        text = str(query or "").strip()
        lower = text.lower().strip("?!. ")

        # ── Math ─────────────────────────────────────────────────────────────
        try:
            from backend.intelligence.tools.computation_tool import ComputationTool
            arith = ComputationTool()._compute_arithmetic(lower)
            if arith and arith.get("expression") and arith.get("result"):
                return f"{arith['expression']} = **{arith['result']}**"
        except Exception:
            pass

        faq_answer = ConversationRouter._curated_faq_answer(query)
        if faq_answer is not None:
            return faq_answer

        if "pythagor" in lower:
            return (
                "The **Pythagorean Theorem** is a fundamental principle in geometry stating that in any right-angled triangle, "
                "the square of the hypotenuse is equal to the sum of the squares of the other two sides:\n\n"
                "$$a^2 + b^2 = c^2$$\n\n"
                "**Components:**\n"
                "- $a$ and $b$: lengths of the two perpendicular sides (legs)\n"
                "- $c$: length of the hypotenuse (the longest side, opposite the 90° angle)\n\n"
                "**Example:**\n"
                "If $a = 3$ and $b = 4$:\n"
                "$$c^2 = 3^2 + 4^2 = 9 + 16 = 25 \\implies c = 5$$"
            )

        # ── Programming languages & frameworks ───────────────────────────────
        if "reverse a string" in lower or "reverse string" in lower:
            return (
                "```python\ndef reverse_string(text: str) -> str:\n    return text[::-1]\n```\n\n"
                "Python slicing with a step of `-1` returns the characters in reverse order."
            )

        is_code_or_task_request = bool(
            re.search(
                r"\b(?:write|create|build|implement|generate|code|program|script|function|class|algorithm|classify|classification|finding|find|solve|fix|debug|how\s+to)\b",
                lower,
            )
        )
        if not is_code_or_task_request:
            if re.search(r"\bfastapi\b", lower):
                return (
                    "FastAPI is a modern Python web framework for building APIs quickly. It uses Python type "
                    "annotations for automatic request validation and generates OpenAPI docs automatically. "
                    "Built on Starlette and Pydantic, it is one of the fastest Python frameworks available."
                )
            if re.search(r"\bdjango\b", lower):
                return (
                    "Django is a high-level Python web framework that encourages rapid development. It follows "
                    "the 'batteries included' philosophy, providing an ORM, admin panel, authentication, and more out of the box."
                )
            if re.search(r"\bflask\b", lower):
                return (
                    "Flask is a lightweight Python web framework. It is minimalist and gives you full control "
                    "over the components you use, making it great for small APIs and microservices."
                )
            if re.search(r"\breact\b", lower):
                return (
                    "React is a JavaScript library developed by Meta for building user interfaces. It uses a "
                    "component-based architecture and a virtual DOM for efficient UI updates."
                )
            if re.search(r"\bnodejs?\b|node\.js\b", lower):
                return (
                    "Node.js is a JavaScript runtime built on Chrome's V8 engine that allows you to run JavaScript "
                    "on the server side. It is event-driven and non-blocking, great for I/O-heavy applications."
                )
            if re.search(r"\bjavascript\b|\bjs\b", lower):
                return (
                    "JavaScript is the primary programming language of the web. It runs in browsers to make "
                    "pages interactive, and also on servers via Node.js. Modern JS (ES6+) supports classes, "
                    "modules, async/await, and much more."
                )
            if re.search(r"\btypescript\b", lower):
                return (
                    "TypeScript is a superset of JavaScript developed by Microsoft. It adds static type "
                    "annotations which help catch bugs at compile time and improve code maintainability."
                )
            if re.search(r"\bc\+\+\b", lower):
                return (
                    "C++ is a high-performance, general-purpose programming language. It extends C with "
                    "object-oriented features and is widely used in game development, operating systems, and embedded systems."
                )
            if re.search(r"\brust\b", lower):
                return (
                    "Rust is a systems programming language focused on safety, speed, and concurrency. "
                    "It prevents memory safety bugs at compile time without a garbage collector."
                )
            if re.search(r"\bgolang\b|\bgo\s+language\b", lower):
                return (
                    "Go (Golang) is an open-source language developed by Google. It is statically typed, compiled, "
                    "and known for its simplicity, fast compilation, and built-in concurrency support."
                )
            if re.search(r"\bpython\b", lower):
                return (
                    "Python is a high-level, general-purpose programming language known for its clean, readable "
                    "syntax. It is widely used in web development, data science, machine learning, automation, "
                    "and scripting. Popular frameworks include Django, Flask, and FastAPI."
                )

            # ── AI / ML / CS concepts ─────────────────────────────────────────────
            if "machine learning" in lower or re.search(r"\b\bml\b\b", lower):
                return (
                    "Machine learning (ML) is a branch of AI where systems learn from data to make predictions "
                    "or decisions without being explicitly programmed. Key types include supervised learning, "
                    "unsupervised learning, and reinforcement learning."
                )
            if re.search(r"\bdeep learning\b", lower):
                return (
                    "Deep learning is a subset of machine learning that uses multi-layer neural networks to learn "
                    "representations of data. It powers image recognition, speech recognition, and large language models."
                )
            if re.search(r"\b(?:nlp|natural language processing)\b", lower):
                return (
                    "Natural Language Processing (NLP) is a field of AI that enables computers to understand, "
                    "interpret, and generate human language. Applications include chatbots, translation, sentiment "
                    "analysis, and text summarization."
                )
            if re.search(r"\b(?:ai|artificial intelligence)\b", lower):
                return (
                    "Artificial Intelligence (AI) is the simulation of human intelligence by machines. It includes "
                    "subfields like machine learning, deep learning, computer vision, and NLP. AI is used in "
                    "healthcare, finance, robotics, and many other domains."
                )
            if "recursion" in lower:
                return (
                    "Recursion is a programming technique where a function solves a problem by calling itself on "
                    "a smaller input. Every recursive function needs a **base case** to stop the calls. "
                    "Example: `factorial(n) = n * factorial(n-1)`, base case: `factorial(0) = 1`."
                )
            if re.search(r"\bapi\b", lower):
                return (
                    "An API (Application Programming Interface) is a set of rules that allows different software "
                    "applications to communicate with each other. REST APIs use HTTP methods like GET, POST, PUT, DELETE."
                )
            if re.search(r"\bdatabase\b|\bsql\b", lower):
                return (
                    "A database is an organized collection of structured data. SQL is used to interact with "
                    "relational databases like PostgreSQL, MySQL, and SQLite. NoSQL databases like MongoDB "
                    "store unstructured or semi-structured data."
                )
            if re.search(r"\bgit\b", lower):
                return (
                    "Git is a distributed version control system that tracks changes in source code. Key concepts "
                    "include commits, branches, merges, and pull requests. GitHub, GitLab, and Bitbucket are "
                    "popular platforms for hosting Git repositories."
                )
            if re.search(r"\bdocker\b", lower):
                return (
                    "Docker is a platform for containerizing applications. Containers package code and dependencies "
                    "together so the app runs consistently across environments."
                )

        # ── General science ───────────────────────────────────────────────────
        if "gravity" in lower:
            return (
                "Gravity is the fundamental force of attraction between objects with mass. On Earth, "
                "objects accelerate toward the ground at 9.8 m/s². Einstein described gravity as the "
                "curvature of spacetime caused by mass."
            )
        if re.search(r"\bphysics\b", lower):
            return (
                "Physics is the natural science that studies matter, energy, and the fundamental forces of the "
                "universe. Key branches include mechanics, thermodynamics, electromagnetism, quantum mechanics, and relativity."
            )

        # ── Spiritual / UniGuru domain ────────────────────────────────────────
        if "karma yoga" in lower:
            return (
                "Karma Yoga is the path of selfless action described in the Bhagavad Gita. It means performing "
                "one's duty sincerely without attachment to personal reward or the fruits of the action."
            )
        if "mahavira" in lower:
            return (
                "Mahavira was the 24th Tirthankara of Jainism. Traditionally dated to the 6th century BCE, "
                "he taught nonviolence (ahimsa), self-discipline, and non-attachment as the path to liberation."
            )

        # ── Fun / casual ──────────────────────────────────────────────────────
        if "joke" in lower:
            return "Why did the developer go broke? Because they used up all their cache! 😄"
        if any(token in lower for token in ("news", "current", "latest", "happening in the world")):
            return "I don't have access to live internet data, so I can't fetch current news or real-time updates."

        # ── Honest status when local LLM endpoint is offline ──────────────────
        return (
            "The AI inference service is currently initializing or unreachable. "
            "Please ensure the local model server is running on port 8001 (run_llm_service.bat) to generate comprehensive answers. "
            "In the meantime, verified knowledge base queries and document search remain available."
        )

    def _build_router_contract_response(
        self,
        decision: str,
        answer: str,
        reason: str,
        query_type: QueryRoutingType,
        route: RouteTarget,
        verification_status: str,
        session_id: Optional[str],
        governance_allowed: bool,
        governance_reason: str,
    ) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())
        signature_payload = f"{decision}|{answer}|{route.value}|{request_id}"
        signature = hashlib.sha256(signature_payload.encode("utf-8")).hexdigest()
        return {
            "decision": decision,
            "answer": answer,
            "session_id": session_id,
            "reason": reason,
            "_resolved_route": route.value,
            "ontology_reference": {
                "concept_id": f"router::{query_type.value.lower()}",
                "domain": "routing",
                "snapshot_version": 0,
                "snapshot_hash": "router-delegated",
                "truth_level": 0,
            },
            "reasoning_trace": {
                "sources_consulted": ["conversation_router"],
                "retrieval_confidence": 0.0,
                "ontology_domain": "routing",
                "verification_status": verification_status,
                "verification_details": f"Delegated via {route.value}",
            },
            "governance_flags": {"safety": not governance_allowed},
            "governance_output": {
                "allowed": governance_allowed,
                "reason": governance_reason,
                "flags": {"router_route": route.value},
            },
            "verification_status": verification_status,
            "status_action": "ALLOW_WITH_DISCLAIMER" if governance_allowed else "REFUSE",
            "enforcement_signature": signature,
            "request_id": request_id,
            "sealed_at": _utc_now_iso(),
            "latency_ms": 0.0,
        }


_DEFAULT_ROUTER = ConversationRouter()


def route_query(query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return _DEFAULT_ROUTER.route_query(query=query, context=context)
