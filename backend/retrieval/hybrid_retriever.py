"""
UniGuru Hybrid Retrieval, Query Preprocessing & Ranking Pipeline
================================================================
Provides configurable, deterministic hybrid retrieval over session-scoped
`StructuredChunk` collections:
  1. Non-destructive QueryPreprocessor (preserves C++, x², a/b, !=, ::, paths, Unicode).
  2. Lexical scorer (BM25-inspired TF-IDF + exact technical identifier & phrase matching).
  3. Reciprocal Rank Fusion (RRF): RRF_score(d) = Σ w_i / (k + rank_i(d)).
  4. Bounded metadata-aware boosting (document name, section, sheet, slide).
  5. Near-duplicate chunk reduction & multi-document diversity support.
  6. Retrieval diagnostics & calibrated insufficient-evidence signaling.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class RetrievalConfig:
    """Centralized configuration for hybrid retrieval and ranking."""

    rrf_k: int = 60
    dense_weight: float = 1.0
    lexical_weight: float = 1.0
    candidate_pool_size: int = 30
    default_top_k: int = 5
    # Bounded metadata boost (small tie-breaker relative to max RRF ~0.0328)
    # Hard-capped at max_metadata_boost (0.0025) so metadata never overpowers strong dense/lexical relevance.
    metadata_boost_doc: float = 0.0012
    metadata_boost_section: float = 0.0008
    metadata_boost_sheet_or_slide: float = 0.0010
    max_metadata_boost: float = 0.0025
    # Near-duplicate Jaccard threshold (for overlapping prose chunks from same doc)
    dedup_jaccard_threshold: float = 0.85
    # Calibrated insufficient-evidence thresholds
    min_dense_confidence: float = 0.24
    min_lexical_confidence: float = 0.15
    # Optional cross-encoder reranking (feature-flagged)
    enable_reranker: bool = False
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_pool_size: int = 20


@dataclass
class ProcessedQuery:
    """Structured output from non-destructive query preprocessing."""

    raw_query: str
    normalized_query: str
    lexical_tokens: List[str]
    exact_identifiers: List[str]
    exact_phrases: List[str]
    mentioned_files: List[str]
    mentioned_sections: List[str]
    mentioned_sheets: List[str]
    mentioned_slides: List[int]


class QueryPreprocessor:
    """
    Non-destructive query preprocessor preserving mathematical notation,
    programming operators/identifiers, file paths, and multilingual Unicode.
    """

    # Matches tokens including C++, C#, !=, ==, ::, a/b, x², snake_case, and Devanagari words
    TOKEN_REGEX = re.compile(
        r"[a-zA-Z0-9_]+/[a-zA-Z0-9_]+"
        r"|[a-zA-Z0-9]+[²³]"
        r"|[a-zA-Z0-9_]+(?:[+#]{1,2}|::[a-zA-Z0-9_]+)+"
        r"|[a-zA-Z0-9_]+"
        r"|[\u0900-\u097F]+"
        r"|!=|==|<=|>=|->|::"
    )
    STOPWORDS: Set[str] = {
        "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "to",
        "for", "of", "and", "or", "with", "what", "which", "how", "does", "do",
        "did", "this", "that", "from", "by", "as", "it", "its", "be", "can",
    }

    @classmethod
    def process(cls, query: str) -> ProcessedQuery:
        raw = str(query or "")
        # Normalize whitespace only; preserve case/symbols for exact identifiers
        normalized = re.sub(r"\s+", " ", raw).strip()

        raw_tokens = cls.TOKEN_REGEX.findall(normalized)
        lexical_tokens: List[str] = []
        exact_identifiers: List[str] = []

        for tok in raw_tokens:
            low = tok.lower()
            if low in cls.STOPWORDS and len(raw_tokens) > 2:
                continue
            lexical_tokens.append(low)
            # Track technical identifiers / operators / formulas for exact boost
            if (
                "_" in tok
                or "::" in tok
                or any(op in tok for op in ("++", "#", "!=", "==", "->", "/", "²", "³"))
                or (any(c.isupper() for c in tok[1:]) and any(c.islower() for c in tok))
            ):
                exact_identifiers.append(low)

        # Quoted exact phrases
        exact_phrases = [m.strip().lower() for m in re.findall(r'"([^"]+)"|\'([^\']+)\'', normalized) for m in m if m.strip()]

        # Metadata hints: filenames, sections/chapters, sheets, slides
        mentioned_files = [m.lower() for m in re.findall(r"[\w\-.]+\.(?:pdf|docx|pptx|txt|md|csv|xlsx|json)", normalized, re.I)]
        mentioned_sections = [m.strip().lower() for m in re.findall(r"(?:section|chapter|part)\s+([0-9]+(?:\.[0-9]+)*|[a-zA-Z0-9_ -]{2,30})", normalized, re.I)]
        mentioned_sheets = [m.strip().lower() for m in re.findall(r"sheet\s+['\"]?([a-zA-Z0-9_ -]{1,30})['\"]?", normalized, re.I)]
        mentioned_slides = [int(m) for m in re.findall(r"slide\s+(\d+)", normalized, re.I)]

        return ProcessedQuery(
            raw_query=raw,
            normalized_query=normalized,
            lexical_tokens=lexical_tokens,
            exact_identifiers=list(dict.fromkeys(exact_identifiers)),
            exact_phrases=exact_phrases,
            mentioned_files=mentioned_files,
            mentioned_sections=mentioned_sections,
            mentioned_sheets=mentioned_sheets,
            mentioned_slides=mentioned_slides,
        )


class HybridRetriever:
    """
    Executes the 6-stage retrieval & ranking pipeline over authorized chunks:
      1. Dense candidate scoring (normalized cosine similarity)
      2. Lexical candidate scoring (BM25-style TF + IDF + exact identifier/phrase match)
      3. Candidate merging
      4. Reciprocal Rank Fusion (RRF)
      5. Bounded metadata-aware ranking
      6. Near-duplicate reduction + Top-K selection + Diagnostics
    """

    def __init__(
        self,
        config: Optional[RetrievalConfig] = None,
        rerank_fn: Optional[Any] = None,
    ):
        self.config = config or RetrievalConfig()
        self._rerank_fn = rerank_fn
        self._cross_encoder = None

    def _apply_reranker(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], bool, float]:
        import os

        env_enabled = os.getenv("UNIGURU_ENABLE_RERANKER", "").strip().lower() in {"1", "true", "yes", "on"}
        if not (self.config.enable_reranker or env_enabled or self._rerank_fn is not None):
            return candidates, False, 0.0
        if len(candidates) <= 1:
            return candidates, False, 0.0

        t0 = time.perf_counter()
        pool = candidates[: max(1, self.config.reranker_pool_size)]
        rest = candidates[len(pool) :]
        try:
            if self._rerank_fn is not None:
                ce_scores = list(self._rerank_fn(query, [c["text"] for c in pool]))
            else:
                if self._cross_encoder is None:
                    from sentence_transformers import CrossEncoder
                    model_name = os.getenv("UNIGURU_RERANKER_MODEL", self.config.reranker_model_name).strip()
                    self._cross_encoder = CrossEncoder(model_name)
                pairs = [(query, c["text"]) for c in pool]
                ce_scores = list(self._cross_encoder.predict(pairs))

            for item, ce in zip(pool, ce_scores):
                item["reranker_score"] = round(float(ce), 6)
            pool.sort(key=lambda x: (x.get("reranker_score", 0.0), x["score"]), reverse=True)
            return pool + rest, True, round((time.perf_counter() - t0) * 1000.0, 3)
        except Exception:
            return candidates, False, round((time.perf_counter() - t0) * 1000.0, 3)

    def rank_candidates(
        self,
        query: str,
        chunk_records: List[Dict[str, Any]],
        dense_scores: List[float],
        top_k: Optional[int] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        t_start = time.perf_counter()
        k_final = top_k or self.config.default_top_k
        if not chunk_records:
            return [], {
                "dense_candidate_count": 0,
                "lexical_candidate_count": 0,
                "merged_candidate_count": 0,
                "final_evidence_count": 0,
                "best_score": 0.0,
                "best_dense_score": 0.0,
                "best_lexical_score": 0.0,
                "score_distribution": {"min": 0.0, "max": 0.0, "mean": 0.0},
                "multi_document": False,
                "distinct_documents": 0,
                "deduplicated_count": 0,
                "insufficient_evidence": True,
                "latency_ms": {"lexical_ms": 0.0, "ranking_ms": 0.0},
            }

        pq = QueryPreprocessor.process(query)

        # Stage 1 & 2: Lexical scoring (BM25-style IDF + exact identifier/phrase bonus)
        t_lex0 = time.perf_counter()
        n_docs = len(chunk_records)
        doc_tokens_list: List[List[str]] = []
        df_counts: Dict[str, int] = {}

        for rec in chunk_records:
            toks = QueryPreprocessor.TOKEN_REGEX.findall(rec["text"].lower())
            doc_tokens_list.append(toks)
            for unique_t in set(toks):
                df_counts[unique_t] = df_counts.get(unique_t, 0) + 1

        avg_dl = sum(len(t) for t in doc_tokens_list) / max(1, n_docs)
        k1, b = 1.2, 0.75

        lexical_scores: List[float] = []
        for idx, rec in enumerate(chunk_records):
            toks = doc_tokens_list[idx]
            dl = len(toks)
            tf_map: Dict[str, int] = {}
            for t in toks:
                tf_map[t] = tf_map.get(t, 0) + 1

            bm25 = 0.0
            for qt in pq.lexical_tokens:
                tf = tf_map.get(qt, 0)
                if tf > 0:
                    df = df_counts.get(qt, 0)
                    idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                    denom = tf + k1 * (1.0 - b + b * (dl / max(1.0, avg_dl)))
                    bm25 += idf * ((tf * (k1 + 1.0)) / max(1e-6, denom))

            # Normalize BM25 roughly by query length and add bounded exact identifier/phrase bonus
            norm_bm25 = bm25 / max(1, len(pq.lexical_tokens))
            text_low = rec["text"].lower()
            ident_hits = sum(1 for ident in pq.exact_identifiers if ident in text_low)
            phrase_hits = sum(1 for phr in pq.exact_phrases if phr in text_low)
            lex_score = norm_bm25 + (0.25 * ident_hits) + (0.35 * phrase_hits)
            lexical_scores.append(lex_score)

        lexical_ms = (time.perf_counter() - t_lex0) * 1000.0

        # Stage 3: Candidate Generation & Ranking Lists
        t_rank0 = time.perf_counter()
        pool_n = min(n_docs, self.config.candidate_pool_size)

        dense_order = sorted(
            range(n_docs),
            key=lambda i: (-dense_scores[i], str(chunk_records[i].get("chunk_id", ""))),
        )[:pool_n]
        lexical_order = [
            i for i in sorted(
                range(n_docs),
                key=lambda i: (-lexical_scores[i], str(chunk_records[i].get("chunk_id", ""))),
            )
            if lexical_scores[i] > 0.0
        ][:pool_n]

        dense_rank_map = {idx: r for r, idx in enumerate(dense_order, start=1)}
        lexical_rank_map = {idx: r for r, idx in enumerate(lexical_order, start=1)}
        merged_indices = list(dict.fromkeys(dense_order + lexical_order))

        # Stage 4 & 5: RRF Fusion + Bounded Metadata-Aware Ranking
        scored_items: List[Dict[str, Any]] = []
        rrf_k = self.config.rrf_k

        for idx in merged_indices:
            d_rank = dense_rank_map.get(idx)
            l_rank = lexical_rank_map.get(idx)
            rrf_dense = (self.config.dense_weight / (rrf_k + d_rank)) if d_rank is not None else 0.0
            rrf_lex = (self.config.lexical_weight / (rrf_k + l_rank)) if l_rank is not None else 0.0
            rrf_score = rrf_dense + rrf_lex

            rec = dict(chunk_records[idx])
            meta_boost = 0.0
            fname_low = str(rec.get("file_name", "")).lower()
            sec_low = str(rec.get("section", "")).lower()
            hctx_low = str(rec.get("heading_context", "")).lower()
            sheet_low = str(rec.get("sheet_name") or "").lower()
            slide_num = rec.get("slide_number")

            if any(mf in fname_low for mf in pq.mentioned_files):
                meta_boost += self.config.metadata_boost_doc
            if any(ms in sec_low or ms in hctx_low for ms in pq.mentioned_sections):
                meta_boost += self.config.metadata_boost_section
            if sheet_low and any(ms == sheet_low or ms in sheet_low for ms in pq.mentioned_sheets):
                meta_boost += self.config.metadata_boost_sheet_or_slide
            if slide_num is not None and slide_num in pq.mentioned_slides:
                meta_boost += self.config.metadata_boost_sheet_or_slide

            # Hard cap total metadata boost so it cannot overpower primary RRF relevance
            meta_boost = min(meta_boost, self.config.max_metadata_boost)

            final_score = rrf_score + meta_boost
            d_score = float(dense_scores[idx])
            l_score = float(lexical_scores[idx])

            rec.update({
                "score": round(final_score, 6),
                "rrf_score": round(rrf_score, 6),
                "dense_score": round(d_score, 4),
                "raw_similarity": round(d_score, 4),
                "lexical_score": round(l_score, 4),
                "metadata_boost": round(meta_boost, 6),
                "dense_rank": d_rank,
                "lexical_rank": l_rank,
            })
            scored_items.append(rec)

        scored_items.sort(
            key=lambda x: (x["score"], x["rrf_score"], x["dense_score"], x["lexical_score"], str(x.get("chunk_id", ""))),
            reverse=True,
        )

        scored_items, reranker_applied, reranker_ms = self._apply_reranker(pq.normalized_query, scored_items)

        # Stage 6: Near-duplicate reduction (preserve complementary evidence)
        selected: List[Dict[str, Any]] = []
        dedup_count = 0
        selected_token_sets: List[Tuple[str, Set[str]]] = []

        for item in scored_items:
            tok_set = set(QueryPreprocessor.TOKEN_REGEX.findall(item["text"].lower()))
            is_dup = False
            for prev_doc_id, prev_set in selected_token_sets:
                if item["document_id"] == prev_doc_id and tok_set and prev_set:
                    inter = len(tok_set.intersection(prev_set))
                    union = len(tok_set.union(prev_set))
                    if union > 0 and (inter / union) >= self.config.dedup_jaccard_threshold:
                        is_dup = True
                        break
            if is_dup:
                dedup_count += 1
                continue

            selected.append(item)
            selected_token_sets.append((item["document_id"], tok_set))
            if len(selected) >= k_final:
                break

        ranking_ms = (time.perf_counter() - t_rank0) * 1000.0

        best_dense = max((x["dense_score"] for x in selected), default=0.0)
        best_lex = max((x["lexical_score"] for x in selected), default=0.0)
        best_score = max((x["score"] for x in selected), default=0.0)
        insufficient = (
            len(selected) == 0
            or (best_dense < self.config.min_dense_confidence and best_lex < self.config.min_lexical_confidence)
        )
        for item in selected:
            item["insufficient_evidence"] = insufficient

        scores_list = [x["score"] for x in selected]
        distinct_docs = len({x["document_id"] for x in selected})

        diagnostics = {
            "dense_candidate_count": len(dense_order),
            "lexical_candidate_count": len(lexical_order),
            "merged_candidate_count": len(merged_indices),
            "final_evidence_count": len(selected),
            "best_score": round(best_score, 6),
            "best_dense_score": round(best_dense, 4),
            "best_lexical_score": round(best_lex, 4),
            "score_distribution": {
                "min": round(min(scores_list), 6) if scores_list else 0.0,
                "max": round(max(scores_list), 6) if scores_list else 0.0,
                "mean": round(sum(scores_list) / len(scores_list), 6) if scores_list else 0.0,
            },
            "multi_document": distinct_docs > 1,
            "distinct_documents": distinct_docs,
            "deduplicated_count": dedup_count,
            "insufficient_evidence": insufficient,
            "reranker_applied": reranker_applied,
            "latency_ms": {
                "lexical_ms": round(lexical_ms, 3),
                "ranking_ms": round(ranking_ms, 3),
                "reranker_ms": reranker_ms,
            },
        }
        return selected, diagnostics
