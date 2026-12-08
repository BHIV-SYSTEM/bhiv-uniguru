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
    r"</?UNTRUSTED_DOCUMENT_EVIDENCE_JSON>",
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
        top_k = max(1, min(10, int(arguments.get("top_k", 4))))
        scope = str(arguments.get("scope", "all")).lower()
        doc_id_filter = str(arguments.get("doc_id") or "").strip()
        document_only = bool(context.metadata.get("document_only")) if isinstance(context.metadata, dict) else False
        if document_only and scope == "all":
            scope = "uploaded"

        if not query:
            return ToolResult(tool_name=self.name, success=False, output={}, error="No query provided.")

        evidence_items: List[EvidenceItem] = []
        diagnostics: Dict[str, Any] = {}
        retrieval_errors: List[str] = []
        attempted_session = False
        attempted_kb = False

        # 1. Search uploaded session documents first (Strict Session + User Isolation)
        if scope in ("uploaded", "all"):
            try:
                from backend.retrieval.document_rag_manager import get_document_rag_manager
                doc_mgr = get_document_rag_manager()
                if context.session_id and doc_mgr.has_session_documents(context.session_id):
                    attempted_session = True
                    doc_chunks, diagnostics = doc_mgr.retrieve_chunks_with_diagnostics(
                        query=query,
                        session_id=context.session_id,
                        top_k=top_k,
                        target_doc_id=doc_id_filter or None,
                        authenticated_user_id=context.user_id,
                        allow_anonymous_default=False if (context.user_id and context.user_id != "default_user") else None,
                    )
                    if diagnostics.get("insufficient_evidence"):
                        doc_chunks = []
                    for c in (doc_chunks or []):
                        if not isinstance(c, dict):
                            continue
                        text_val = str(c.get("text") or "").strip()
                        if not text_val:
                            continue
                        sanitized_content = self._sanitize_evidence_text(text_val)
                        evidence_items.append(
                            EvidenceItem(
                                source=c.get("file_name") or "uploaded_doc",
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
                retrieval_errors.append(f"session_retrieval: {exc}")

        # 2. Search curriculum knowledge base if not strictly restricted to uploaded docs
        if not document_only and scope in ("knowledge_base", "all") and (not evidence_items or scope == "knowledge_base"):
            candidates = []
            attempted_kb = True
            try:
                if os.getenv("DISABLE_FAISS_TEST") != "1":
                    from pathlib import Path
                    from backend.retrieval import unified_rag_engine

                    has_active_index = (
                        Path(unified_rag_engine.DB_PATH).is_file()
                        and Path(unified_rag_engine.FAISS_PATH).is_file()
                    )
                    index_is_warm = unified_rag_engine.UnifiedRAGEngine._instance is not None
                    if has_active_index and index_is_warm:
                        rag_engine = unified_rag_engine.get_unified_engine()
                        if rag_engine is not None:
                            candidates = rag_engine.retrieve(query=query, top_k=top_k)
            except Exception as exc:
                logger.warning(
                    "Indexed curriculum retrieval failed; trying the Markdown knowledge base: %s",
                    type(exc).__name__,
                )
                retrieval_errors.append(f"kb_retrieval: {exc}")

            if not candidates:
                try:
                    from backend.retrieval.retriever import AdvancedRetriever
                    candidates = AdvancedRetriever(top_n=top_k).retrieve_multi(
                        query,
                        include_dense=False,
                    )
                except Exception as exc:
                    logger.warning(
                        "Markdown knowledge base retrieval failed: %s",
                        type(exc).__name__,
                    )
                    retrieval_errors.append(f"markdown_kb_retrieval: {exc}")

            for cand in (candidates or []):
                if not isinstance(cand, dict):
                    continue
                raw_content = str(cand.get("content") or cand.get("text") or "").strip()
                if not raw_content:
                    continue
                meta = cand.get("metadata") if isinstance(cand.get("metadata"), dict) else {}
                sanitized_content = self._sanitize_evidence_text(raw_content)
                evidence_items.append(
                    EvidenceItem(
                        source=(
                            cand.get("source_name")
                            or cand.get("path")
                            or cand.get("file_name")
                            or cand.get("file")
                            or "knowledge_base"
                        ),
                        page=meta.get("page_number", cand.get("page_number", 1)),
                        section=meta.get("section") or cand.get("title") or cand.get("keyword", "Curriculum"),
                        content=sanitized_content,
                        score=float(
                            cand.get("score")
                            or cand.get("fusion_score")
                            or cand.get("confidence")
                            or 0.0
                        ),
                        chunk_index=cand.get("chunk_id"),
                    )
                )

        # Sort combined evidence by score descending
        evidence_items.sort(key=lambda x: x.score, reverse=True)
        filtered = evidence_items[:top_k]

        if retrieval_errors and not filtered and (attempted_session or attempted_kb):
            retrieval_status = "FAILED"
        elif not filtered:
            retrieval_status = "INSUFFICIENT_EVIDENCE"
        else:
            retrieval_status = "SUCCESS"

        diagnostics = dict(diagnostics or {})
        diagnostics["insufficient_evidence"] = not bool(filtered)
        if retrieval_errors:
            diagnostics["retrieval_errors"] = retrieval_errors
        diagnostics["retrieval_status"] = retrieval_status

        insufficient_evidence = not bool(filtered)
        return ToolResult(
            tool_name=self.name,
            success=(retrieval_status != "FAILED"),
            output={
                "documents": [e.to_dict() for e in filtered],
                "evidence": [e.to_dict() for e in filtered],
                "count": len(filtered),
                "top_score": filtered[0].score if filtered else 0.0,
                "has_matches": bool(filtered),
                "insufficient_evidence": insufficient_evidence,
                "retrieval_status": retrieval_status,
                "diagnostics": diagnostics,
            },
            error="; ".join(retrieval_errors) if retrieval_status == "FAILED" else None,
            metadata={"session_id": context.session_id, "user_id": context.user_id, "scope": scope},
        )
