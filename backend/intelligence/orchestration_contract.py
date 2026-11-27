"""
UniGuru Centralized Orchestration Contract
==========================================
Defines the standard internal execution contracts, structured data models,
and interfaces for the Central Intelligence System.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class IntentCategory(str, Enum):
    DIRECT_EXPLANATION = "DIRECT_EXPLANATION"
    MATHEMATICAL_REASONING = "MATHEMATICAL_REASONING"
    PROGRAMMING_AND_CODE = "PROGRAMMING_AND_CODE"
    DOCUMENT_QUERY = "DOCUMENT_QUERY"
    SCIENTIFIC_INQUIRY = "SCIENTIFIC_INQUIRY"
    HUMANITIES_AND_SOCIAL = "HUMANITIES_AND_SOCIAL"
    RESEARCH_ANALYSIS = "RESEARCH_ANALYSIS"
    GREETING_AND_IDENTITY = "GREETING_AND_IDENTITY"
    SYSTEM_COMMAND = "SYSTEM_COMMAND"
    UNKNOWN = "UNKNOWN"


class TaskRequirement(str, Enum):
    DIRECT_GENERATION = "DIRECT_GENERATION"
    NEEDS_DOCUMENT_RETRIEVAL = "NEEDS_DOCUMENT_RETRIEVAL"
    NEEDS_COMPUTATION = "NEEDS_COMPUTATION"
    NEEDS_CODE_ANALYSIS = "NEEDS_CODE_ANALYSIS"
    NEEDS_PHYSICS_CALCULATION = "NEEDS_PHYSICS_CALCULATION"
    NEEDS_SESSION_IDENTITY = "NEEDS_SESSION_IDENTITY"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    NOT_REQUIRED = "NOT_REQUIRED"
    UNVERIFIED = "UNVERIFIED"
    NO_VERIFIED_KNOWLEDGE = "NO_VERIFIED_KNOWLEDGE"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"


class ClaimSupportStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    INVALID_CITATION = "INVALID_CITATION"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass
class StructuredCitation:
    """Traceable citation linking a response claim to an authorized EvidenceItem."""
    citation_id: str
    source: str
    document_id: str = ""
    chunk_id: str = ""
    page: Optional[int] = None
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    section: Optional[str] = None
    heading_context: str = ""
    valid: bool = True
    validation_note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "citation_id": self.citation_id,
            "source": self.source,
            "document_id": self.document_id,
            "chunk_id": self.chunk_id,
            "page": self.page,
            "slide_number": self.slide_number,
            "sheet_name": self.sheet_name,
            "section": self.section,
            "heading_context": self.heading_context,
            "valid": self.valid,
            "validation_note": self.validation_note,
        }


@dataclass
class EvidenceItem:
    """Structured evidence retrieved from documents or curriculum knowledge bases."""
    source: str
    content: str
    score: float
    page: Optional[int] = None
    section: Optional[str] = None
    chunk_index: Optional[int] = None
    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    content_type: str = "prose"
    heading_context: str = ""
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    dense_score: Optional[float] = None
    lexical_score: Optional[float] = None

    @property
    def citation_label(self) -> str:
        parts = [self.source]
        if self.slide_number:
            parts.append(f"Slide {self.slide_number}")
        elif self.page:
            parts.append(f"Page {self.page}")
        if self.sheet_name:
            parts.append(f"Sheet: '{self.sheet_name}'")
        if self.section:
            parts.append(f"Section: '{self.section}'")
        return f"[{', '.join(parts)}]"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "document_id": self.document_id,
            "chunk_id": self.chunk_id,
            "page": self.page,
            "slide_number": self.slide_number,
            "sheet_name": self.sheet_name,
            "section": self.section,
            "heading_context": self.heading_context,
            "content_type": self.content_type,
            "content": self.content,
            "score": round(self.score, 6),
            "dense_score": self.dense_score,
            "lexical_score": self.lexical_score,
            "citation": self.citation_label,
        }


@dataclass
class ToolCall:
    """A tool invocation requested by the central intelligence layer."""
    tool_name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass
class ToolResult:
    """Structured deterministic result produced by a capability tool."""
    tool_name: str
    success: bool
    output: Any
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "metadata": self.metadata,
        }


@dataclass
class ConversationTurn:
    role: str
    content: str
    timestamp: Optional[str] = None


@dataclass
class ConversationContext:
    session_id: str
    user_id: str = "default_user"
    turns: List[ConversationTurn] = field(default_factory=list)
    active_document_ids: List[str] = field(default_factory=list)
    target_language: str = "en"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OrchestrationPlan:
    """Reasoning decision made by central intelligence before taking action."""
    intent: IntentCategory
    task_requirements: List[TaskRequirement]
    tool_calls: List[ToolCall] = field(default_factory=list)
    direct_llm_sufficient: bool = True
    reasoning: str = ""


@dataclass
class VerificationDecision:
    status: VerificationStatus
    confidence: float
    unsupported_claims: List[str] = field(default_factory=list)
    citations: List[str] = field(default_factory=list)
    explanation: str = ""
    claim_status: ClaimSupportStatus = ClaimSupportStatus.SUPPORTED
    structured_citations: List[StructuredCitation] = field(default_factory=list)
    invalid_citations: List[str] = field(default_factory=list)
    supported_claims: List[str] = field(default_factory=list)
    verification_latency_ms: float = 0.0


@dataclass
class OrchestratedResponse:
    """Final unified response contract returned by the intelligence architecture."""
    query: str
    answer: str
    decision: str
    verification_status: VerificationStatus
    confidence: float
    citations: List[str] = field(default_factory=list)
    evidence: List[EvidenceItem] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    routing: Dict[str, Any] = field(default_factory=dict)
    latency_ms: float = 0.0
    debug_trace: Dict[str, Any] = field(default_factory=dict)
    structured_citations: List[StructuredCitation] = field(default_factory=list)
    claim_status: ClaimSupportStatus = ClaimSupportStatus.SUPPORTED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "answer": self.answer,
            "decision": self.decision,
            "verification_status": self.verification_status.value,
            "claim_status": self.claim_status.value,
            "confidence": round(self.confidence, 4),
            "citations": self.citations,
            "structured_citations": [c.to_dict() for c in self.structured_citations],
            "evidence": [e.to_dict() for e in self.evidence],
            "tools_used": self.tools_used,
            "routing": self.routing,
            "latency_ms": round(self.latency_ms, 2),
            "source_type": self.routing.get("source_type", "llm_central_intelligence"),
            "verified": self.verification_status == VerificationStatus.VERIFIED,
            "retrieved_evidence": bool(self.evidence),
        }
