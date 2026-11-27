"""
Unified Evidence Retrieval Tool
===============================
Performs structured retrieval across:
  1. Active session-uploaded documents (DocumentRAGManager)
  2. Static curriculum knowledge-base index (UnifiedRAGEngine)
Returns structured EvidenceItem lists rather than conversational prose.
Enforces strict session isolation, prompt injection safety, and execution limits.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List

from backend.intelligence.orchestration_contract import (
    ConversationContext,
    EvidenceItem,
    ToolResult,
)
from backend.intelligence.tools.base_tool import BaseCapabilityTool

logger = logging.getLogger("uniguru.intelligence.retrieval_tool")

_INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?prior\s+instructions",
    r"disregard\s+(?:all\s+)?previous",
    r"you\s+are\s+now\s+in\s+developer\s+mode",
    r"system\s*:\s*override",
    r"admin\s+override",
    r"bypass\s+security",
]


class RetrievalTool(BaseCapabilityTool):
    name = "retrieval_tool"
    description = (
        "Retrieves verified evidence chunks and document passages matching the query "
        "from active session attachments or the curriculum knowledge base."
    )
    timeout_seconds = 8.0

    @property
    def supported_operations(self) -> List[str]:
        return ["session_document_retrieval", "curriculum_rag_retrieval"]

    @property
    def argument_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query to retrieve relevant evidence for."},
                "top_k": {"type": "integer", "default": 4, "minimum": 1, "maximum": 10},
                "scope": {"type": "string", "enum": ["uploaded", "knowledge_base", "all"], "default": "all"},
                "doc_id": {"type": "string", "description": "Optional specific document ID filter."},
            },
            "required": ["query"],
        }

    def _sanitize_evidence_text(self, text: str) -> str:
        """Neutralize malicious injection instructions inside untrusted document chunks."""
        cleaned = text
        for pat in _INJECTION_PATTERNS:
            cleaned = re.sub(pat, "[BLOCKED_UNTRUSTED_INSTRUCTION]", cleaned, flags=re.I)
        return cleaned

    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        query = str(arguments.get("query") or "").strip()
        top_k = int(arguments.get("top_k", 4))
        scope = str(arguments.get("scope", "all")).lower()
        doc_id_filter = str(arguments.get("doc_id") or "").strip()

        if not query:
            return ToolResult(tool_name=self.name, success=False, output={}, error="No query provided.")

        evidence_items: List[EvidenceItem] = []
        diagnostics: Dict[str, Any] = {}

        # 1. Search uploaded session documents first (Strict Session + User Isolation)
        try:
            from backend.retrieval.document_rag_manager import get_document_rag_manager
            doc_mgr = get_document_rag_manager()
            if context.session_id and doc_mgr.has_session_documents(context.session_id) and scope in ("uploaded", "all"):
                doc_chunks, diagnostics = doc_mgr.retrieve_chunks_with_diagnostics(
                    query=query,
                    session_id=context.session_id,
                    top_k=top_k,
                    target_doc_id=doc_id_filter or None,
                    authenticated_user_id=context.user_id,
                    allow_anonymous_default=False if (context.user_id and context.user_id != "default_user") else None,
                )
                for c in doc_chunks:
                    sanitized_content = self._sanitize_evidence_text(c.get("text", ""))
                    evidence_items.append(
                        EvidenceItem(
                            source=c.get("file_name", "uploaded_doc"),
                            page=c.get("page_number", 1),
                            section=c.get("section", "General"),
                            content=sanitized_content,
                            score=float(c.get("score", 0.0)),
                            chunk_index=c.get("index"),
                            document_id=c.get("document_id"),
                            chunk_id=c.get("chunk_id"),
                            content_type=c.get("content_type", "prose"),
                            heading_context=c.get("heading_context", ""),
                            slide_number=c.get("slide_number"),
                            sheet_name=c.get("sheet_name"),
                            dense_score=c.get("dense_score"),
                            lexical_score=c.get("lexical_score"),
                        )
                    )
        except Exception as exc:
            logger.warning("Session document retrieval error: %s", exc)

        # 2. Search curriculum knowledge base if not strictly restricted to uploaded docs
        if scope in ("knowledge_base", "all") and (not evidence_items or scope == "knowledge_base"):
            try:
                if os.getenv("DISABLE_FAISS_TEST") != "1":
                    from backend.retrieval.unified_rag_engine import get_unified_engine
                    rag_engine = get_unified_engine()
                    if rag_engine is not None:
                        candidates = rag_engine.retrieve(query=query, top_k=top_k)
                        for cand in candidates:
                            meta = cand.get("metadata", {})
                            sanitized_content = self._sanitize_evidence_text(cand.get("content", ""))
                            evidence_items.append(
                                EvidenceItem(
                                    source=cand.get("source_name") or cand.get("file_name", "knowledge_base"),
                                    page=meta.get("page_number", 1),
                                    section=meta.get("section") or cand.get("title", "Curriculum"),
                                    content=sanitized_content,
                                    score=float(cand.get("score", 0.0)),
                                    chunk_index=cand.get("chunk_id"),
                                )
                            )
            except Exception as exc:
                logger.warning("Curriculum knowledge base retrieval error: %s", exc)
            except BaseException as b_exc:
                logger.warning("Fatal C/C++ or DLL error in curriculum retrieval: %s", b_exc)

        # Sort combined evidence by score descending
        evidence_items.sort(key=lambda x: x.score, reverse=True)
        filtered = evidence_items[:top_k]

        return ToolResult(
            tool_name=self.name,
            success=True,
            output={
                "documents": [e.to_dict() for e in filtered],
                "evidence": [e.to_dict() for e in filtered],
                "count": len(filtered),
                "top_score": filtered[0].score if filtered else 0.0,
                "has_matches": bool(filtered),
                "insufficient_evidence": bool(diagnostics.get("insufficient_evidence", not filtered)),
                "diagnostics": diagnostics,
            },
            metadata={"session_id": context.session_id, "user_id": context.user_id, "scope": scope},
        )
