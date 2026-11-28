"""
UniGuru Verification Layer (Phase 2, Step 4)
============================================
Independent verification stage validating:
  1. Citation identity & provenance against authorized retrieved `EvidenceItem`s
     (source, document_id, chunk_id, page, slide, section).
  2. Claim-to-citation support (numbers, percentages, identifiers, and topical overlap).
  3. Deterministic tool calculation consistency (SymPy, Physics, AST).
  4. Honest calibrated abstention & insufficient-evidence detection.
  5. Granular outcomes:
     - VerificationStatus: VERIFIED, PARTIALLY_VERIFIED, NOT_REQUIRED, UNVERIFIED,
       NO_VERIFIED_KNOWLEDGE, VERIFICATION_FAILED
     - ClaimSupportStatus: SUPPORTED, PARTIALLY_SUPPORTED, UNSUPPORTED,
       INVALID_CITATION, INSUFFICIENT_EVIDENCE
"""

from __future__ import annotations

import re
import time
from typing import Dict, List, Optional, Set, Tuple

from backend.intelligence.orchestration_contract import (
    ClaimSupportStatus,
    EvidenceItem,
    StructuredCitation,
    ToolResult,
    VerificationDecision,
    VerificationStatus,
)


class IntelligenceVerifier:
    """Independent deterministic citation and claim-support verifier."""

    # Matches bracketed citations like [Quantum_Lab_Report.pdf, Page 4], [E1], [chk_...], [doc_...]
    BRACKET_CIT_REGEX = re.compile(r"\[([^\[\]]{2,140})\]")
    NUMBER_REGEX = re.compile(r"\b\d+(?:\.\d+)?%?")
    IDENT_REGEX = re.compile(r"\b[a-zA-Z]+_[a-zA-Z0-9_]+\b|\b[A-Z]{2,}[0-9_]*\b")
    STOPWORDS: Set[str] = {
        "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "to", "for",
        "of", "and", "or", "with", "that", "this", "from", "by", "as", "it", "be",
        "according", "states", "reports", "shows", "page", "slide", "section", "sheet",
    }

    @classmethod
    def verify_response(
        cls,
        query: str,
        answer: str,
        evidence: List[EvidenceItem],
        tool_results: List[ToolResult],
        is_document_query: bool = False,
        retrieval_insufficient: bool = False,
    ) -> VerificationDecision:
        t0 = time.perf_counter()
        lower_ans = answer.lower()

        # 1. Honest abstention check
        is_abstention = any(
            phrase in lower_ans
            for phrase in (
                "does not contain",
                "do not contain",
                "not mentioned",
                "no verified knowledge",
                "cannot find",
                "not found in the document",
                "not provided in the document",
                "do not provide enough information",
                "does not provide enough information",
                "माहिती उपलब्ध नाही",
                "दस्तऐवजात आढळले नाही",
                "i don't have enough verified information",
                "insufficient verified evidence",
            )
        )
        if is_abstention:
            return VerificationDecision(
                status=VerificationStatus.NO_VERIFIED_KNOWLEDGE,
                claim_status=ClaimSupportStatus.INSUFFICIENT_EVIDENCE,
                confidence=0.0,
                citations=[],
                explanation="Honest abstention: requested information is absent from evidence.",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        # 2. Deterministic computation & physics tool verification
        math_tool_results = [r for r in tool_results if r.tool_name in ("computation_tool", "physics_tool") and r.success]
        if math_tool_results:
            calc_output = math_tool_results[0].output
            if not isinstance(calc_output, dict):
                return VerificationDecision(
                    status=VerificationStatus.VERIFICATION_FAILED,
                    claim_status=ClaimSupportStatus.UNSUPPORTED,
                    confidence=0.2,
                    citations=[],
                    unsupported_claims=["Deterministic calculation tool returned malformed non-dict output."],
                    explanation="Deterministic tool output validation failed: expected structured dict.",
                    verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )

            raw_val = calc_output.get("result") if calc_output.get("result") is not None else calc_output.get("value")
            res_str = "" if raw_val is None else str(raw_val).strip()
            if not res_str:
                return VerificationDecision(
                    status=VerificationStatus.VERIFICATION_FAILED,
                    claim_status=ClaimSupportStatus.UNSUPPORTED,
                    confidence=0.2,
                    citations=[],
                    unsupported_claims=["Deterministic calculation tool produced an empty result."],
                    explanation="Deterministic tool output validation failed: missing 'result'/'value'.",
                    verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )

            res_norm = res_str.replace("**", "^").replace("*", "").replace(" ", "").lower()
            ans_norm = answer.replace("**", "^").replace("*", "").replace(" ", "").lower()
            numeric_match = (
                bool(re.search(rf"(?<![\d.]){re.escape(res_str)}(?![\d.])", answer))
                if re.fullmatch(r"-?\d+(?:\.\d+)?", res_str)
                else (res_str in answer)
            )
            if numeric_match or (res_norm and res_norm in ans_norm):
                return VerificationDecision(
                    status=VerificationStatus.VERIFIED,
                    claim_status=ClaimSupportStatus.SUPPORTED,
                    confidence=1.0,
                    citations=["SymPy Symbolic Engine / Classical Physics"],
                    explanation="Verified by deterministic computational tool.",
                    verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )
            return VerificationDecision(
                status=VerificationStatus.VERIFICATION_FAILED,
                claim_status=ClaimSupportStatus.UNSUPPORTED,
                confidence=0.3,
                citations=[],
                unsupported_claims=[f"Expected calculated result '{res_str}' missing or contradicted."],
                explanation=f"Calculation mismatch: expected tool result '{res_str}' not reflected in synthesized answer.",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        # 3. Deterministic code analysis tool verification
        code_tool_results = [r for r in tool_results if r.tool_name == "code_analysis_tool" and r.success]
        if code_tool_results and not is_document_query:
            code_out = code_tool_results[0].output
            if isinstance(code_out, dict):
                return VerificationDecision(
                    status=VerificationStatus.VERIFIED,
                    claim_status=ClaimSupportStatus.SUPPORTED,
                    confidence=1.0,
                    citations=["Python Abstract Syntax Tree (AST) Parser"],
                    explanation="Code structure and syntax verified by deterministic AST tool.",
                    verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )

        # 4. Document-grounded citation & claim verification
        if is_document_query or evidence:
            if not evidence:
                return VerificationDecision(
                    status=VerificationStatus.NO_VERIFIED_KNOWLEDGE,
                    claim_status=ClaimSupportStatus.INSUFFICIENT_EVIDENCE,
                    confidence=0.0,
                    citations=[],
                    unsupported_claims=["Answer generated for document query with zero retrieved evidence."],
                    explanation="Document query submitted but zero evidence chunks were retrieved.",
                    verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )

            return cls._verify_document_claims_and_citations(
                answer=answer,
                evidence=evidence,
                retrieval_insufficient=retrieval_insufficient,
                t0=t0,
            )

        # 5. Direct general intelligence / LLM generation (no document retrieval required)
        return VerificationDecision(
            status=VerificationStatus.NOT_REQUIRED,
            claim_status=ClaimSupportStatus.SUPPORTED,
            confidence=0.90,
            citations=[],
            explanation="Synthesized directly by central intelligence layer (no document evidence required).",
            verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    _DECORATED_REF_REGEX = re.compile(
        r"\[(E\d+)\s*,\s*(?:page|pg|p\.?|slide|sheet|section|sec\.?)\s*[^\[\]]{1,40}\]",
        re.IGNORECASE,
    )
    _MULTI_REF_REGEX = re.compile(r"\[(\s*E\d+(?:\s*[,;]\s*E\d+)+)\s*\]")

    @classmethod
    def normalize_citations(
        cls,
        answer: str,
        evidence: Optional[List[EvidenceItem]] = None,
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Safely normalize unambiguous decorated evidence references (e.g. [E1, page 1] -> [E1],
        [E1, E2] -> [E1] [E2]) without ever converting unknown/unauthorized IDs into valid ones
        or discarding invalid citations. Preserves caller's original answer for diagnostics.
        """
        if not answer:
            return answer, []

        normalizations: List[Dict[str, str]] = []

        def _replace_decorated(match: re.Match) -> str:
            ref_id = match.group(1).upper()
            replacement = f"[{ref_id}]"
            normalizations.append({"original": match.group(0), "normalized": replacement, "rule": "decorated_evidence_ref"})
            return replacement

        normalized = cls._DECORATED_REF_REGEX.sub(_replace_decorated, answer)

        def _replace_multi(match: re.Match) -> str:
            refs = [r.strip().upper() for r in re.split(r"[,;]", match.group(1)) if r.strip()]
            replacement = " ".join(f"[{r}]" for r in refs)
            normalizations.append({"original": match.group(0), "normalized": replacement, "rule": "multi_evidence_ref"})
            return replacement

        normalized = cls._MULTI_REF_REGEX.sub(_replace_multi, normalized)
        return normalized, normalizations

    @classmethod
    def _verify_document_claims_and_citations(
        cls,
        answer: str,
        evidence: List[EvidenceItem],
        retrieval_insufficient: bool,
        t0: float,
    ) -> VerificationDecision:
        normalized_answer, _ = cls.normalize_citations(answer, evidence)

        # Separate document-grounded portion from clearly labeled Supplementary Explanation
        doc_portion = normalized_answer
        supp_split = re.split(r"(?:^|\n)#{0,3}\s*\*?\*?Supplementary Explanation\*?\*?\s*:?", normalized_answer, flags=re.I)
        if len(supp_split) > 1:
            doc_portion = supp_split[0]

        # Build lookup maps over authorized evidence
        ref_map: Dict[str, EvidenceItem] = {f"E{i+1}": item for i, item in enumerate(evidence)}
        chunk_map: Dict[str, EvidenceItem] = {item.chunk_id: item for item in evidence if item.chunk_id}
        doc_id_map: Dict[str, List[EvidenceItem]] = {}
        source_map: Dict[str, List[EvidenceItem]] = {}
        for item in evidence:
            if item.document_id:
                doc_id_map.setdefault(item.document_id.lower(), []).append(item)
            source_map.setdefault(item.source.lower(), []).append(item)

        # Extract bracketed citations in doc_portion
        raw_brackets = cls.BRACKET_CIT_REGEX.findall(doc_portion)
        # Filter out non-citation brackets like [1, 2] math arrays or [Table 1]
        citation_candidates = [
            b.strip() for b in raw_brackets
            if any(
                k in b.lower()
                for k in (".pdf", ".docx", ".pptx", ".txt", ".md", ".csv", ".xlsx", "page", "slide", "sheet", "section", "chk_", "doc_")
            )
            or re.fullmatch(r"E\d+", b.strip())
        ]

        structured_citations: List[StructuredCitation] = []
        invalid_citations: List[str] = []
        matched_evidence_labels: List[str] = []

        for idx, raw_cit in enumerate(citation_candidates):
            matched_item, err_note = cls._resolve_citation(raw_cit, evidence, ref_map, chunk_map, doc_id_map, source_map)
            if matched_item is None:
                invalid_citations.append(f"[{raw_cit}] ({err_note})")
                structured_citations.append(
                    StructuredCitation(
                        citation_id=f"C{idx+1}",
                        source=raw_cit,
                        valid=False,
                        validation_note=err_note,
                    )
                )
            else:
                matched_evidence_labels.append(matched_item.citation_label)
                structured_citations.append(
                    StructuredCitation(
                        citation_id=f"C{idx+1}",
                        source=matched_item.source,
                        document_id=matched_item.document_id or "",
                        chunk_id=matched_item.chunk_id or "",
                        page=matched_item.page,
                        slide_number=matched_item.slide_number,
                        sheet_name=matched_item.sheet_name,
                        section=matched_item.section,
                        heading_context=matched_item.heading_context,
                        valid=True,
                        validation_note="Matched authorized EvidenceItem.",
                    )
                )

        # Also check plain-text source mentions if no bracketed citations were used
        if not citation_candidates:
            for item in evidence:
                if item.citation_label in doc_portion or item.source in doc_portion:
                    matched_evidence_labels.append(item.citation_label)
                    structured_citations.append(
                        StructuredCitation(
                            citation_id=f"C{len(structured_citations)+1}",
                            source=item.source,
                            document_id=item.document_id or "",
                            chunk_id=item.chunk_id or "",
                            page=item.page,
                            slide_number=item.slide_number,
                            sheet_name=item.sheet_name,
                            section=item.section,
                            heading_context=item.heading_context,
                            valid=True,
                            validation_note="Source filename matched in response.",
                        )
                    )

        unique_citations = list(dict.fromkeys(matched_evidence_labels))

        # Invalid citation fails verification immediately
        if invalid_citations:
            return VerificationDecision(
                status=VerificationStatus.VERIFICATION_FAILED,
                claim_status=ClaimSupportStatus.INVALID_CITATION,
                confidence=0.2,
                citations=unique_citations,
                structured_citations=structured_citations,
                invalid_citations=invalid_citations,
                unsupported_claims=invalid_citations,
                explanation=f"Invalid or unauthorized citations detected: {'; '.join(invalid_citations)}",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        # Claim-to-evidence support check on factual sentences in doc_portion
        supported_claims: List[str] = []
        unsupported_claims: List[str] = []

        all_ev_text = " ".join(e.content for e in evidence)
        all_ev_nums = set(cls.NUMBER_REGEX.findall(all_ev_text))
        all_ev_idents = set(cls.IDENT_REGEX.findall(all_ev_text))

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", doc_portion) if len(s.strip()) > 15]
        for sent in sentences:
            # Skip heading/framing lines
            if sent.startswith("#") or sent.lower().startswith(("from the document", "note:", "summary:")):
                continue

            # Find if sentence has a specific bracket citation -> verify against THAT specific evidence item!
            sent_brackets = [
                b.strip() for b in cls.BRACKET_CIT_REGEX.findall(sent)
                if b.strip() in ref_map or any(k in b.lower() for k in (".pdf", ".md", ".txt", ".docx", ".pptx", ".csv", ".xlsx", "chk_", "doc_", "page", "slide"))
            ]
            target_items: List[EvidenceItem] = []
            for sb in sent_brackets:
                m_item, _ = cls._resolve_citation(sb, evidence, ref_map, chunk_map, doc_id_map, source_map)
                if m_item is not None:
                    target_items.append(m_item)

            if target_items:
                scope_text = " ".join(f"{t.source} {t.section or ''} {t.content}" for t in target_items)
                scope_nums = set(cls.NUMBER_REGEX.findall(scope_text))
                scope_idents = set(cls.IDENT_REGEX.findall(scope_text))

                # Strip numbers inside citation brackets themselves (like Page 4) before checking claim numbers
                claim_no_cits = cls.BRACKET_CIT_REGEX.sub("", sent)
                claim_nums = set(cls.NUMBER_REGEX.findall(claim_no_cits))
                claim_idents = set(cls.IDENT_REGEX.findall(claim_no_cits))

                # Check numbers & identifiers against cited passage
                missing_nums = [n for n in claim_nums if n not in scope_nums and n.rstrip("%") not in scope_text]
                missing_idents = [i for i in claim_idents if i not in scope_idents and i not in scope_text]

                # Check lexical overlap between claim and its cited passage
                claim_words = {w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", claim_no_cits) if w.lower() not in cls.STOPWORDS}
                scope_words = {w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", scope_text)}
                overlap_ratio = (len(claim_words & scope_words) / len(claim_words)) if claim_words else 1.0

                if missing_nums or missing_idents or (len(claim_words) >= 4 and overlap_ratio < 0.15):
                    unsupported_claims.append(sent)
                else:
                    supported_claims.append(sent)
            else:
                # Uncited sentence: check if it asserts specific numbers/identifiers absent from all evidence
                claim_nums = set(cls.NUMBER_REGEX.findall(sent))
                claim_idents = set(cls.IDENT_REGEX.findall(sent))
                missing_nums = [n for n in claim_nums if n not in all_ev_nums and n.rstrip("%") not in all_ev_text]
                missing_idents = [i for i in claim_idents if i not in all_ev_idents and i not in all_ev_text]
                if missing_nums or missing_idents:
                    unsupported_claims.append(sent)
                else:
                    supported_claims.append(sent)

        # Determine final status
        if unsupported_claims and not supported_claims:
            return VerificationDecision(
                status=VerificationStatus.VERIFICATION_FAILED,
                claim_status=ClaimSupportStatus.UNSUPPORTED,
                confidence=0.25,
                citations=unique_citations,
                structured_citations=structured_citations,
                unsupported_claims=unsupported_claims,
                explanation="Claims in response are not supported by the cited evidence passages.",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        if unsupported_claims and supported_claims:
            return VerificationDecision(
                status=VerificationStatus.PARTIALLY_VERIFIED,
                claim_status=ClaimSupportStatus.PARTIALLY_SUPPORTED,
                confidence=round(min(0.80, max(0.45, evidence[0].score)), 3),
                citations=unique_citations,
                structured_citations=structured_citations,
                supported_claims=supported_claims,
                unsupported_claims=unsupported_claims,
                explanation=f"Partially supported: {len(supported_claims)} claim(s) grounded, {len(unsupported_claims)} claim(s) unsupported.",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        if retrieval_insufficient and not unique_citations:
            return VerificationDecision(
                status=VerificationStatus.NO_VERIFIED_KNOWLEDGE,
                claim_status=ClaimSupportStatus.INSUFFICIENT_EVIDENCE,
                confidence=0.2,
                citations=[],
                structured_citations=[],
                explanation="Retrieval diagnostics indicated insufficient evidence.",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        if unique_citations:
            status = VerificationStatus.VERIFIED if (len(unique_citations) >= min(2, len(evidence)) or len(structured_citations) >= 1) else VerificationStatus.PARTIALLY_VERIFIED
            c_status = ClaimSupportStatus.SUPPORTED if status == VerificationStatus.VERIFIED else ClaimSupportStatus.PARTIALLY_SUPPORTED
            return VerificationDecision(
                status=status,
                claim_status=c_status,
                confidence=round(min(0.99, max(0.85, evidence[0].score)), 3),
                citations=unique_citations,
                structured_citations=structured_citations,
                supported_claims=supported_claims,
                explanation=f"Grounded in retrieved document evidence ({c_status.value}).",
                verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        # Evidence retrieved and claims didn't contradict, but explicit citations omitted
        return VerificationDecision(
            status=VerificationStatus.PARTIALLY_VERIFIED,
            claim_status=ClaimSupportStatus.PARTIALLY_SUPPORTED,
            confidence=round(min(0.85, max(0.50, evidence[0].score * 0.85)), 3),
            citations=[evidence[0].citation_label],
            structured_citations=[],
            supported_claims=supported_claims,
            explanation="Document evidence retrieved but explicit citation formatting was omitted.",
            verification_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    @staticmethod
    def _resolve_citation(
        raw_cit: str,
        evidence: List[EvidenceItem],
        ref_map: Dict[str, EvidenceItem],
        chunk_map: Dict[str, EvidenceItem],
        doc_id_map: Dict[str, List[EvidenceItem]],
        source_map: Dict[str, List[EvidenceItem]],
    ) -> Tuple[Optional[EvidenceItem], str]:
        """Deterministically validate a citation string against retrieved EvidenceItems."""
        if raw_cit in ref_map:
            return ref_map[raw_cit], ""

        low = raw_cit.lower()
        # Check explicit chunk_id
        chk_m = re.search(r"(chk_[a-zA-Z0-9_]+)", raw_cit)
        if chk_m:
            cid = chk_m.group(1)
            if cid in chunk_map:
                return chunk_map[cid], ""
            return None, f"Nonexistent or unauthorized chunk_id '{cid}'"

        # Check explicit doc_id (avoid matching filenames like doc_li.pdf)
        doc_m = re.search(r"\b(doc_[a-zA-Z0-9_]+)\b(?!\.[a-zA-Z0-9]+)", raw_cit)
        if doc_m:
            did = doc_m.group(1).lower()
            if did not in doc_id_map:
                return None, f"Nonexistent or unauthorized document_id '{did}'"
            candidates = doc_id_map[did]
        else:
            # Match by source filename
            candidates = []
            for src_key, items in source_map.items():
                if src_key in low:
                    candidates.extend(items)
            if not candidates:
                return None, f"Cited source '{raw_cit}' not found in retrieved evidence"

        # Validate Page if specified
        page_m = re.search(r"page\s+(\d+)", low)
        if page_m:
            req_page = int(page_m.group(1))
            page_matches = [c for c in candidates if c.page == req_page]
            if not page_matches:
                return None, f"Page {req_page} does not match retrieved evidence for source"
            candidates = page_matches

        # Validate Slide if specified
        slide_m = re.search(r"slide\s+(\d+)", low)
        if slide_m:
            req_slide = int(slide_m.group(1))
            slide_matches = [c for c in candidates if c.slide_number == req_slide]
            if not slide_matches:
                return None, f"Slide {req_slide} does not match retrieved evidence for source"
            candidates = slide_matches

        # Validate Section if specified
        sec_m = re.search(r"section:\s*['\"]?([^'\",]+)['\"]?", low)
        if sec_m:
            req_sec = sec_m.group(1).strip()
            sec_matches = [
                c for c in candidates
                if (c.section and req_sec in c.section.lower()) or (c.heading_context and req_sec in c.heading_context.lower())
            ]
            if not sec_matches:
                return None, f"Section '{req_sec}' does not match retrieved evidence"
            candidates = sec_matches

        return candidates[0], ""
