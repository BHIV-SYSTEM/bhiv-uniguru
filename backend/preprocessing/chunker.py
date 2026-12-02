"""
Structure-Aware, Token-Budgeted Document Chunker for UniGuru
============================================================
Provides:
  1. `TextChunk` & `TextChunker`: Legacy-compatible character/sentence chunker.
  2. `TokenCounter`: Uses the actual embedding model tokenizer (`all-MiniLM-L6-v2`)
     with a deterministic fallback when offline/unavailable.
  3. `IntelligentDocumentChunker`: Converts Step 1 `ExtractedDocument` (with
     `ContentBlock` hierarchy, pages, tables, slides, spreadsheets, code blocks)
     into retrieval-ready `StructuredChunk` objects respecting real embedding
     token limits, provenance, overlap, and ownership isolation.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from backend.preprocessing.chunking_contract import ChunkingConfig, StructuredChunk
from backend.preprocessing.extraction_contract import (
    ContentBlock,
    ContentBlockType,
    ExtractedDocument,
    ExtractionStatus,
)

logger = logging.getLogger("uniguru.preprocessing.chunker")


@dataclass
class TextChunk:
    chunk_id: str
    document_id: str
    chunk_index: int
    page_number: int
    text: str
    char_count: int
    word_count: int
    language: str
    domain: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TextChunker:
    """
    Legacy-compatible chunker splitting text into overlapping chunks respecting
    sentence, paragraph, and Sanskrit/Hindi/Marathi punctuation marks (। and ॥).
    """

    SENTENCE_SPLIT_REGEX = re.compile(r"(?<=[.!?।॥\n])\s+")

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 150,
        min_chunk_size: int = 100,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    def chunk_document(
        self,
        text: str,
        document_id: str,
        language: str = "english",
        domain: str = "general",
        default_page_number: int = 1,
        source_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        clean_text = text.strip()
        if not clean_text:
            return []

        sentences = [s.strip() for s in self.SENTENCE_SPLIT_REGEX.split(clean_text) if s.strip()]
        if not sentences:
            sentences = [clean_text]

        chunks: List[TextChunk] = []
        current_sentences: List[str] = []
        current_length = 0
        chunk_idx = 0

        for sentence in sentences:
            sent_len = len(sentence)

            if sent_len > self.chunk_size:
                if current_sentences:
                    chunk_text = " ".join(current_sentences).strip()
                    if len(chunk_text) >= self.min_chunk_size:
                        chunks.append(
                            self._create_chunk(
                                chunk_text, document_id, chunk_idx, default_page_number,
                                language, domain, source_metadata,
                            )
                        )
                        chunk_idx += 1
                    current_sentences = []
                    current_length = 0

                step = max(1, self.chunk_size - self.chunk_overlap)
                for start in range(0, sent_len, step):
                    sub = sentence[start : start + self.chunk_size].strip()
                    if len(sub) >= self.min_chunk_size:
                        chunks.append(
                            self._create_chunk(
                                sub, document_id, chunk_idx, default_page_number,
                                language, domain, source_metadata,
                            )
                        )
                        chunk_idx += 1
                continue

            if current_length + sent_len > self.chunk_size and current_sentences:
                chunk_text = " ".join(current_sentences).strip()
                if len(chunk_text) >= self.min_chunk_size:
                    chunks.append(
                        self._create_chunk(
                            chunk_text, document_id, chunk_idx, default_page_number,
                            language, domain, source_metadata,
                        )
                    )
                    chunk_idx += 1

                overlap_sentences: List[str] = []
                overlap_len = 0
                for s in reversed(current_sentences):
                    if overlap_len + len(s) <= self.chunk_overlap:
                        overlap_sentences.insert(0, s)
                        overlap_len += len(s)
                    else:
                        break

                current_sentences = overlap_sentences
                current_length = overlap_len

            current_sentences.append(sentence)
            current_length += sent_len

        if current_sentences:
            chunk_text = " ".join(current_sentences).strip()
            if len(chunk_text) >= self.min_chunk_size or not chunks:
                chunks.append(
                    self._create_chunk(
                        chunk_text, document_id, chunk_idx, default_page_number,
                        language, domain, source_metadata,
                    )
                )

        return chunks

    @staticmethod
    def _create_chunk(
        text: str,
        document_id: str,
        chunk_idx: int,
        page_number: int,
        language: str,
        domain: str,
        source_metadata: Optional[Dict[str, Any]],
    ) -> TextChunk:
        words = re.findall(r"[\u0900-\u097F\w]+", text)
        return TextChunk(
            chunk_id=f"chk_{document_id}_{chunk_idx:04d}",
            document_id=document_id,
            chunk_index=chunk_idx,
            page_number=page_number,
            text=text,
            char_count=len(text),
            word_count=len(words),
            language=language,
            domain=domain,
            metadata=source_metadata or {},
        )


class TokenCounter:
    """
    Token counter aligned with the active SentenceTransformer embedding model.
    Uses `AutoTokenizer` from local cache when available, with a deterministic
    regex subword estimator fallback.
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", tokenizer: Any = None):
        self.model_name = model_name
        self._tokenizer = tokenizer
        self.backend_name = "custom_injected" if tokenizer is not None else "uninitialized"

    def _ensure_tokenizer(self) -> None:
        if self._tokenizer is not None or self.backend_name == "heuristic_fallback":
            return
        try:
            from transformers import AutoTokenizer
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name, local_files_only=True)
            self.backend_name = f"hf_tokenizer:{self.model_name}"
        except Exception as exc:
            logger.debug(f"Could not load local HF tokenizer '{self.model_name}', using heuristic fallback: {exc}")
            self.backend_name = "heuristic_fallback"

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        self._ensure_tokenizer()
        if self._tokenizer is not None:
            # Exclude special tokens [CLS]/[SEP] because max_tokens already reserves special_tokens_count
            return len(self._tokenizer.encode(text, add_special_tokens=False, truncation=False))
        # Deterministic subword approximation (~1.35 tokens per word/symbol)
        pieces = re.findall(r"[\u0900-\u097F\w]+|[^\s\w]", text)
        return max(1, int(len(pieces) * 1.25))


class IntelligentDocumentChunker:
    """
    Structure-aware, token-budgeted document chunker operating on Step 1 `ExtractedDocument`.
    Preserves headings, pages, tables (with repeated headers), code blocks, slides,
    and spreadsheet sheets without merging unrelated sections or exceeding embedding limits.
    """

    SENTENCE_SPLIT_REGEX = re.compile(r"(?<=[.!?।॥])\s+|\n+")
    FENCED_CODE_REGEX = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
    INDEXABLE_STATUSES = {ExtractionStatus.SUCCESS, ExtractionStatus.PARTIAL}

    def __init__(self, config: Optional[ChunkingConfig] = None, token_counter: Optional[TokenCounter] = None):
        self.config = config or ChunkingConfig()
        self.token_counter = token_counter or TokenCounter(model_name=self.config.embedding_model_name)

    def chunk_extracted_document(
        self,
        extracted_doc: ExtractedDocument,
        user_id: str = "default_user",
        session_id: str = "default_session",
        doc_version: Optional[str] = None,
    ) -> List[StructuredChunk]:
        """Convert an ExtractedDocument into validated, retrieval-ready StructuredChunks."""
        if extracted_doc.status not in self.INDEXABLE_STATUSES:
            logger.info(
                f"Skipping chunking for '{extracted_doc.file_name}' "
                f"(status={extracted_doc.status.value})."
            )
            return []

        raw_text = (extracted_doc.raw_text or "").strip()
        if not raw_text and not extracted_doc.blocks:
            return []

        version_seed = doc_version or hashlib.sha256(raw_text.encode("utf-8", errors="replace")).hexdigest()[:8]
        cfg_hash = self.config.config_hash
        doc_title = extracted_doc.title or extracted_doc.file_name

        # Prepare blocks (expand fenced code blocks inside paragraphs if any)
        blocks = self._prepare_blocks(extracted_doc)
        if not blocks:
            return []

        raw_chunks: List[StructuredChunk] = []

        # Route specialized tabular/slide formats or unified block stream
        if extracted_doc.file_type in ("csv", "xlsx"):
            raw_chunks.extend(
                self._chunk_spreadsheet_blocks(
                    blocks, extracted_doc, doc_title, user_id, session_id, version_seed, cfg_hash
                )
            )
        elif extracted_doc.file_type == "pptx":
            raw_chunks.extend(
                self._chunk_slide_blocks(
                    blocks, extracted_doc, doc_title, user_id, session_id, version_seed, cfg_hash
                )
            )
        else:
            raw_chunks.extend(
                self._chunk_general_blocks(
                    blocks, extracted_doc, doc_title, user_id, session_id, version_seed, cfg_hash
                )
            )

        # Final validation pass (token ceiling, non-empty, sequential chunk_index & deterministic IDs)
        return self.validate_and_finalize_chunks(
            raw_chunks, extracted_doc.document_id, version_seed, cfg_hash
        )

    def _prepare_blocks(self, doc: ExtractedDocument) -> List[ContentBlock]:
        """Normalize blocks and split out embedded Markdown fenced code blocks."""
        source_blocks = list(doc.blocks) if doc.blocks else []
        if not source_blocks and doc.pages:
            for p in doc.pages:
                if p.blocks:
                    source_blocks.extend(p.blocks)
                elif p.raw_text.strip():
                    for idx, para in enumerate(p.raw_text.split("\n\n")):
                        if para.strip():
                            source_blocks.append(
                                ContentBlock(
                                    block_id=f"{doc.document_id}_p{p.page_number}_b{idx}",
                                    block_type=ContentBlockType.PARAGRAPH,
                                    text=para.strip(),
                                    page_number=p.page_number,
                                    order_index=idx,
                                )
                            )
        if not source_blocks and doc.raw_text.strip():
            for idx, para in enumerate(doc.raw_text.split("\n\n")):
                if para.strip():
                    source_blocks.append(
                        ContentBlock(
                            block_id=f"{doc.document_id}_b{idx}",
                            block_type=ContentBlockType.PARAGRAPH,
                            text=para.strip(),
                            page_number=1,
                            order_index=idx,
                        )
                    )

        if not self.config.preserve_code_blocks or doc.file_type in ("csv", "xlsx", "pptx"):
            return source_blocks

        expanded: List[ContentBlock] = []
        for blk in source_blocks:
            if blk.block_type == ContentBlockType.PARAGRAPH and "```" in blk.text:
                last_end = 0
                sub_idx = 0
                for match in self.FENCED_CODE_REGEX.finditer(blk.text):
                    before = blk.text[last_end : match.start()].strip()
                    if before:
                        expanded.append(
                            ContentBlock(
                                block_id=f"{blk.block_id}_pre{sub_idx}",
                                block_type=ContentBlockType.PARAGRAPH,
                                text=before,
                                page_number=blk.page_number,
                                section=blk.section,
                                order_index=blk.order_index,
                            )
                        )
                        sub_idx += 1
                    lang = match.group(1).strip() or "plaintext"
                    code_body = match.group(2).strip()
                    if code_body:
                        expanded.append(
                            ContentBlock(
                                block_id=f"{blk.block_id}_code{sub_idx}",
                                block_type=ContentBlockType.CODE,
                                text=f"```{lang}\n{code_body}\n```",
                                page_number=blk.page_number,
                                section=blk.section,
                                order_index=blk.order_index,
                                metadata={"language": lang},
                            )
                        )
                        sub_idx += 1
                    last_end = match.end()
                after = blk.text[last_end:].strip()
                if after:
                    expanded.append(
                        ContentBlock(
                            block_id=f"{blk.block_id}_post{sub_idx}",
                            block_type=ContentBlockType.PARAGRAPH,
                            text=after,
                            page_number=blk.page_number,
                            section=blk.section,
                            order_index=blk.order_index,
                        )
                    )
            else:
                expanded.append(blk)
        return expanded

    # ------------------------------------------------------------------
    # General Documents (PDF, DOCX, MD, TXT, JSON)
    # ------------------------------------------------------------------
    def _chunk_general_blocks(
        self,
        blocks: List[ContentBlock],
        doc: ExtractedDocument,
        doc_title: str,
        user_id: str,
        session_id: str,
        version_seed: str,
        cfg_hash: str,
    ) -> List[StructuredChunk]:
        chunks: List[StructuredChunk] = []
        heading_stack: Dict[int, str] = {}
        current_chapter: Optional[str] = None
        current_section: str = "General"

        # Active prose accumulator within current section
        prose_units: List[Tuple[str, str, int]] = []  # (text, block_id, page_number)
        last_prose_chunk_section: Optional[str] = None
        prev_overlap_units: List[Tuple[str, str, int]] = []

        def get_heading_state() -> Tuple[Optional[str], str, Optional[str], List[str], str]:
            levels = sorted(heading_stack.keys())
            hierarchy = [heading_stack[lvl] for lvl in levels]
            chap = heading_stack.get(1) or current_chapter
            sec = hierarchy[-1] if hierarchy else current_section
            parent = hierarchy[-2] if len(hierarchy) >= 2 else None
            ctx_str = " > ".join(hierarchy)
            return chap, sec, parent, hierarchy, ctx_str

        def build_prefix(ctx_str: str) -> str:
            if ctx_str:
                return f"[Document: {doc_title} | {ctx_str}]\n"
            return f"[Document: {doc_title}]\n"

        def flush_prose() -> None:
            nonlocal prose_units, last_prose_chunk_section, prev_overlap_units
            if not prose_units:
                return

            chap, sec, parent, hierarchy, ctx_str = get_heading_state()
            prefix = build_prefix(ctx_str)
            prefix_tokens = self.token_counter.count_tokens(prefix)
            budget = max(40, self.config.target_tokens - prefix_tokens)
            hard_budget = max(40, self.config.max_tokens - prefix_tokens)

            # Seed with controlled overlap only if staying in the same section
            units_to_pack: List[Tuple[str, str, int, bool]] = []
            has_overlap = False
            overlap_toks = 0
            if last_prose_chunk_section == sec and prev_overlap_units:
                for u_txt, u_bid, u_pg in prev_overlap_units:
                    units_to_pack.append((u_txt, u_bid, u_pg, True))
                    overlap_toks += self.token_counter.count_tokens(u_txt)
                has_overlap = True

            for u_txt, u_bid, u_pg in prose_units:
                units_to_pack.append((u_txt, u_bid, u_pg, False))

            # Split into token-budgeted prose chunks at sentence boundaries
            packed_groups = self._pack_units_by_tokens(units_to_pack, budget, hard_budget)

            for g_idx, group in enumerate(packed_groups):
                # Inject controlled overlap from previous group within the same flush_prose() call
                overlap_toks_here = 0
                used_overlap = False
                if g_idx == 0:
                    used_overlap = has_overlap and any(item[3] for item in group)
                    overlap_toks_here = overlap_toks if used_overlap else 0
                elif prev_overlap_units:
                    ov_toks = sum(self.token_counter.count_tokens(u[0]) for u in prev_overlap_units)
                    group_toks = sum(self.token_counter.count_tokens(item[0]) for item in group)
                    if ov_toks + group_toks <= hard_budget:
                        group = [(u[0], u[1], u[2], True) for u in prev_overlap_units] + group
                        used_overlap = True
                        overlap_toks_here = ov_toks

                body = "\n\n".join(item[0] for item in group).strip()
                if not body:
                    continue
                full_text = f"{prefix}{body}"
                tok_count = self.token_counter.count_tokens(full_text)
                block_ids = list(dict.fromkeys(item[1] for item in group))
                pages = sorted(set(item[2] for item in group if item[2]))
                p_num = pages[0] if pages else 1
                p_range = (pages[0], pages[-1]) if len(pages) > 1 else None

                chunks.append(
                    self._make_chunk(
                        document_id=doc.document_id,
                        user_id=user_id,
                        session_id=session_id,
                        chunk_index=len(chunks),
                        text=full_text,
                        token_count=tok_count,
                        content_type="prose",
                        document_title=doc_title,
                        chapter=chap,
                        section=sec,
                        parent_heading=parent,
                        heading_context=ctx_str,
                        heading_hierarchy=hierarchy,
                        page_number=p_num,
                        page_range=p_range,
                        source_block_ids=block_ids,
                        overlap_with_prev=used_overlap,
                        overlap_token_count=overlap_toks_here,
                        version_seed=version_seed,
                        cfg_hash=cfg_hash,
                    )
                )

                # Compute trailing overlap for next prose chunk in same section
                prev_overlap_units = self._extract_trailing_overlap(group, self.config.overlap_tokens)
                last_prose_chunk_section = sec

            prose_units = []

        for blk in blocks:
            b_type = blk.block_type
            b_page = blk.page_number or 1

            if b_type == ContentBlockType.HEADING:
                # Flush prose from previous section before changing heading context
                if prose_units:
                    flush_prose()
                    prev_overlap_units = []
                    last_prose_chunk_section = None

                raw_heading_text = blk.text.strip()
                heading_lines = raw_heading_text.splitlines()
                heading_title = heading_lines[0].strip() if heading_lines else raw_heading_text
                trailing_body = "\n".join(heading_lines[1:]).strip() if len(heading_lines) > 1 else ""

                lvl = blk.heading_level or 2
                # Clear deeper subheadings
                for k in [k for k in heading_stack if k >= lvl]:
                    del heading_stack[k]
                heading_stack[lvl] = heading_title
                if lvl == 1:
                    current_chapter = heading_title
                current_section = heading_title

                if trailing_body:
                    prose_units.append((trailing_body, blk.block_id, b_page))
                continue

            if b_type == ContentBlockType.TABLE:
                flush_prose()
                prev_overlap_units = []
                chap, sec, parent, hierarchy, ctx_str = get_heading_state()
                chunks.extend(
                    self._chunk_table_block(
                        blk, doc.document_id, doc_title, user_id, session_id,
                        chap, sec, parent, hierarchy, ctx_str, b_page,
                        version_seed, cfg_hash, start_idx=len(chunks),
                    )
                )
                continue

            if b_type == ContentBlockType.CODE:
                flush_prose()
                prev_overlap_units = []
                chap, sec, parent, hierarchy, ctx_str = get_heading_state()
                chunks.extend(
                    self._chunk_code_block(
                        blk, doc.document_id, doc_title, user_id, session_id,
                        chap, sec, parent, hierarchy, ctx_str, b_page,
                        version_seed, cfg_hash, start_idx=len(chunks),
                    )
                )
                continue

            # Normal PARAGRAPH or LIST_ITEM
            txt = blk.text.strip()
            if txt:
                prose_units.append((txt, blk.block_id, b_page))

        flush_prose()
        if not chunks and (doc.raw_text or "").strip():
            chap, sec, parent, hierarchy, ctx_str = get_heading_state()
            prefix = build_prefix(ctx_str)
            fallback_body = (doc.raw_text or "").strip()
            full_text = f"{prefix}{fallback_body}"
            chunks.append(
                self._make_chunk(
                    document_id=doc.document_id,
                    user_id=user_id,
                    session_id=session_id,
                    chunk_index=0,
                    text=full_text,
                    token_count=self.token_counter.count_tokens(full_text),
                    content_type="prose",
                    document_title=doc_title,
                    chapter=chap,
                    section=sec,
                    parent_heading=parent,
                    heading_context=ctx_str,
                    heading_hierarchy=hierarchy,
                    page_number=1,
                    source_block_ids=[b.block_id for b in blocks[:1]],
                    version_seed=version_seed,
                    cfg_hash=cfg_hash,
                )
            )
        return chunks

    def _pack_units_by_tokens(
        self,
        units: List[Tuple[str, str, int, bool]],
        target_budget: int,
        hard_budget: int,
    ) -> List[List[Tuple[str, str, int, bool]]]:
        """Pack paragraph units into token-bounded groups, splitting oversized paragraphs at sentences."""
        # Expand any single unit exceeding hard_budget into sentence units first
        expanded: List[Tuple[str, str, int, bool]] = []
        for txt, bid, pg, is_ov in units:
            if self.token_counter.count_tokens(txt) <= hard_budget:
                expanded.append((txt, bid, pg, is_ov))
            else:
                sentences = [s.strip() for s in self.SENTENCE_SPLIT_REGEX.split(txt) if s.strip()]
                if not sentences:
                    sentences = [txt]
                for sent in sentences:
                    if self.token_counter.count_tokens(sent) <= hard_budget:
                        expanded.append((sent, bid, pg, is_ov))
                    else:
                        # Word-level split only when a single sentence exceeds hard_budget
                        for piece in self._split_text_by_tokens(sent, hard_budget):
                            expanded.append((piece, bid, pg, is_ov))

        groups: List[List[Tuple[str, str, int, bool]]] = []
        current_group: List[Tuple[str, str, int, bool]] = []
        current_tokens = 0

        for unit in expanded:
            u_toks = self.token_counter.count_tokens(unit[0])
            # Separator tokens (~2)
            added = u_toks + (2 if current_group else 0)
            if current_group and (current_tokens + added > target_budget):
                # If only overlap units are in current_group and new unit fits hard_budget, keep going unless > hard_budget
                only_overlap = all(x[3] for x in current_group)
                if not (only_overlap and current_tokens + added <= hard_budget):
                    groups.append(current_group)
                    current_group = []
                    current_tokens = 0
                    added = u_toks

            current_group.append(unit)
            current_tokens += added

        if current_group:
            # Avoid emitting an overlap-only trailing group
            if not (groups and all(x[3] for x in current_group)):
                groups.append(current_group)

        return groups

    def _extract_trailing_overlap(
        self,
        group: List[Tuple[str, str, int, bool]],
        overlap_budget: int,
    ) -> List[Tuple[str, str, int]]:
        if overlap_budget <= 0:
            return []
        # Split the last non-overlap units into sentences and take trailing sentences up to overlap_budget
        candidates: List[Tuple[str, str, int]] = []
        for txt, bid, pg, is_ov in group:
            if is_ov:
                continue
            sents = [s.strip() for s in self.SENTENCE_SPLIT_REGEX.split(txt) if s.strip()]
            for s in sents:
                candidates.append((s, bid, pg))

        selected: List[Tuple[str, str, int]] = []
        used = 0
        for s_txt, bid, pg in reversed(candidates):
            s_toks = self.token_counter.count_tokens(s_txt)
            if used + s_toks <= overlap_budget:
                selected.insert(0, (s_txt, bid, pg))
                used += s_toks
            else:
                break
        return selected

    def _split_text_by_tokens(self, text: str, max_toks: int) -> List[str]:
        words = text.split()
        if not words:
            return [text]
        pieces: List[str] = []
        buf: List[str] = []
        for w in words:
            cand = " ".join(buf + [w])
            if buf and self.token_counter.count_tokens(cand) > max_toks:
                pieces.append(" ".join(buf))
                buf = [w]
            else:
                buf.append(w)
        if buf:
            pieces.append(" ".join(buf))
        return pieces

    # ------------------------------------------------------------------
    # Table Handling (Repeat Headers, Preserve Rows)
    # ------------------------------------------------------------------
    def _chunk_table_block(
        self,
        blk: ContentBlock,
        document_id: str,
        doc_title: str,
        user_id: str,
        session_id: str,
        chap: Optional[str],
        sec: str,
        parent: Optional[str],
        hierarchy: List[str],
        ctx_str: str,
        page_num: int,
        version_seed: str,
        cfg_hash: str,
        start_idx: int,
    ) -> List[StructuredChunk]:
        rows = [r.strip() for r in blk.text.splitlines() if r.strip()]
        if not rows:
            return []

        prefix = f"[Document: {doc_title} | {ctx_str} | Table]\n" if ctx_str else f"[Document: {doc_title} | Table]\n"
        header_row = rows[0] if self.config.repeat_table_headers else ""
        data_rows = rows[1:] if (self.config.repeat_table_headers and len(rows) > 1) else rows

        header_block = f"{prefix}{header_row}\n" if header_row and data_rows is not rows else prefix
        header_tokens = self.token_counter.count_tokens(header_block)
        budget = max(30, self.config.max_tokens - header_tokens)

        result: List[StructuredChunk] = []
        current_rows: List[str] = []
        current_toks = 0

        for row in data_rows:
            r_toks = self.token_counter.count_tokens(row) + 1
            if current_rows and current_toks + r_toks > budget:
                body = "\n".join(current_rows)
                full_text = f"{header_block}{body}".strip()
                result.append(
                    self._make_chunk(
                        document_id=document_id,
                        user_id=user_id,
                        session_id=session_id,
                        chunk_index=start_idx + len(result),
                        text=full_text,
                        token_count=self.token_counter.count_tokens(full_text),
                        content_type="table",
                        document_title=doc_title,
                        chapter=chap,
                        section=sec,
                        parent_heading=parent,
                        heading_context=ctx_str,
                        heading_hierarchy=hierarchy,
                        page_number=page_num,
                        source_block_ids=[blk.block_id],
                        version_seed=version_seed,
                        cfg_hash=cfg_hash,
                        extra_meta={**blk.metadata, "table_header": header_row, "row_count": len(current_rows)},
                    )
                )
                current_rows = []
                current_toks = 0
            current_rows.append(row)
            current_toks += r_toks

        if current_rows or not result:
            body = "\n".join(current_rows)
            full_text = f"{header_block}{body}".strip()
            result.append(
                self._make_chunk(
                    document_id=document_id,
                    user_id=user_id,
                    session_id=session_id,
                    chunk_index=start_idx + len(result),
                    text=full_text,
                    token_count=self.token_counter.count_tokens(full_text),
                    content_type="table",
                    document_title=doc_title,
                    chapter=chap,
                    section=sec,
                    parent_heading=parent,
                    heading_context=ctx_str,
                    heading_hierarchy=hierarchy,
                    page_number=page_num,
                    source_block_ids=[blk.block_id],
                    version_seed=version_seed,
                    cfg_hash=cfg_hash,
                    extra_meta={**blk.metadata, "table_header": header_row, "row_count": len(current_rows)},
                )
            )
        return result

    # ------------------------------------------------------------------
    # Code Block Handling
    # ------------------------------------------------------------------
    def _chunk_code_block(
        self,
        blk: ContentBlock,
        document_id: str,
        doc_title: str,
        user_id: str,
        session_id: str,
        chap: Optional[str],
        sec: str,
        parent: Optional[str],
        hierarchy: List[str],
        ctx_str: str,
        page_num: int,
        version_seed: str,
        cfg_hash: str,
        start_idx: int,
    ) -> List[StructuredChunk]:
        lang = blk.metadata.get("language", "plaintext")
        prefix = f"[Document: {doc_title} | {ctx_str} | Code ({lang})]\n" if ctx_str else f"[Document: {doc_title} | Code ({lang})]\n"
        full_candidate = f"{prefix}{blk.text}".strip()
        if self.token_counter.count_tokens(full_candidate) <= self.config.max_tokens:
            return [
                self._make_chunk(
                    document_id=document_id,
                    user_id=user_id,
                    session_id=session_id,
                    chunk_index=start_idx,
                    text=full_candidate,
                    token_count=self.token_counter.count_tokens(full_candidate),
                    content_type="code",
                    document_title=doc_title,
                    chapter=chap,
                    section=sec,
                    parent_heading=parent,
                    heading_context=ctx_str,
                    heading_hierarchy=hierarchy,
                    page_number=page_num,
                    source_block_ids=[blk.block_id],
                    version_seed=version_seed,
                    cfg_hash=cfg_hash,
                    extra_meta={"programming_language": lang},
                )
            ]

        # Split oversized code block at line boundaries
        lines = blk.text.splitlines()
        prefix_tokens = self.token_counter.count_tokens(prefix)
        budget = max(30, self.config.max_tokens - prefix_tokens)
        result: List[StructuredChunk] = []
        buf: List[str] = []
        buf_toks = 0

        for line in lines:
            l_toks = self.token_counter.count_tokens(line) + 1
            if buf and buf_toks + l_toks > budget:
                chunk_text = f"{prefix}" + "\n".join(buf)
                result.append(
                    self._make_chunk(
                        document_id=document_id,
                        user_id=user_id,
                        session_id=session_id,
                        chunk_index=start_idx + len(result),
                        text=chunk_text,
                        token_count=self.token_counter.count_tokens(chunk_text),
                        content_type="code",
                        document_title=doc_title,
                        chapter=chap,
                        section=sec,
                        parent_heading=parent,
                        heading_context=ctx_str,
                        heading_hierarchy=hierarchy,
                        page_number=page_num,
                        source_block_ids=[blk.block_id],
                        version_seed=version_seed,
                        cfg_hash=cfg_hash,
                        extra_meta={"programming_language": lang},
                    )
                )
                buf = []
                buf_toks = 0
            buf.append(line)
            buf_toks += l_toks

        if buf:
            chunk_text = f"{prefix}" + "\n".join(buf)
            result.append(
                self._make_chunk(
                    document_id=document_id,
                    user_id=user_id,
                    session_id=session_id,
                    chunk_index=start_idx + len(result),
                    text=chunk_text,
                    token_count=self.token_counter.count_tokens(chunk_text),
                    content_type="code",
                    document_title=doc_title,
                    chapter=chap,
                    section=sec,
                    parent_heading=parent,
                    heading_context=ctx_str,
                    heading_hierarchy=hierarchy,
                    page_number=page_num,
                    source_block_ids=[blk.block_id],
                    version_seed=version_seed,
                    cfg_hash=cfg_hash,
                    extra_meta={"programming_language": lang},
                )
            )
        return result

    # ------------------------------------------------------------------
    # Presentation Slides (PPTX)
    # ------------------------------------------------------------------
    def _chunk_slide_blocks(
        self,
        blocks: List[ContentBlock],
        doc: ExtractedDocument,
        doc_title: str,
        user_id: str,
        session_id: str,
        version_seed: str,
        cfg_hash: str,
    ) -> List[StructuredChunk]:
        slides: Dict[int, List[ContentBlock]] = {}
        for blk in blocks:
            s_num = blk.slide_number or blk.page_number or 1
            slides.setdefault(s_num, []).append(blk)

        chunks: List[StructuredChunk] = []
        for s_num in sorted(slides.keys()):
            s_blocks = slides[s_num]
            slide_title = next(
                (b.text.strip() for b in s_blocks if b.block_type == ContentBlockType.HEADING),
                f"Slide {s_num}",
            )
            prefix = f"[Document: {doc_title} | Slide {s_num}: {slide_title}]\n"
            body_parts = [b.text.strip() for b in s_blocks if b.text.strip()]
            full_text = f"{prefix}" + "\n".join(body_parts)
            if self.token_counter.count_tokens(full_text) <= self.config.max_tokens:
                chunks.append(
                    self._make_chunk(
                        document_id=doc.document_id,
                        user_id=user_id,
                        session_id=session_id,
                        chunk_index=len(chunks),
                        text=full_text,
                        token_count=self.token_counter.count_tokens(full_text),
                        content_type="slide",
                        document_title=doc_title,
                        section=f"Slide {s_num}: {slide_title}",
                        heading_context=f"Slide {s_num}: {slide_title}",
                        heading_hierarchy=[slide_title],
                        page_number=s_num,
                        slide_number=s_num,
                        source_block_ids=[b.block_id for b in s_blocks],
                        version_seed=version_seed,
                        cfg_hash=cfg_hash,
                    )
                )
            else:
                # Split oversized slide content while preserving slide_number and slide_title
                prefix_toks = self.token_counter.count_tokens(prefix)
                budget = max(30, self.config.target_tokens - prefix_toks)
                hard_budget = max(30, self.config.max_tokens - prefix_toks)
                units = [(b.text.strip(), b.block_id, s_num, False) for b in s_blocks if b.text.strip()]
                for group in self._pack_units_by_tokens(units, budget, hard_budget):
                    text_g = f"{prefix}" + "\n".join(item[0] for item in group)
                    chunks.append(
                        self._make_chunk(
                            document_id=doc.document_id,
                            user_id=user_id,
                            session_id=session_id,
                            chunk_index=len(chunks),
                            text=text_g,
                            token_count=self.token_counter.count_tokens(text_g),
                            content_type="slide",
                            document_title=doc_title,
                            section=f"Slide {s_num}: {slide_title}",
                            heading_context=f"Slide {s_num}: {slide_title}",
                            heading_hierarchy=[slide_title],
                            page_number=s_num,
                            slide_number=s_num,
                            source_block_ids=list(dict.fromkeys(item[1] for item in group)),
                            version_seed=version_seed,
                            cfg_hash=cfg_hash,
                        )
                    )
        return chunks

    # ------------------------------------------------------------------
    # Spreadsheets (CSV / XLSX)
    # ------------------------------------------------------------------
    def _chunk_spreadsheet_blocks(
        self,
        blocks: List[ContentBlock],
        doc: ExtractedDocument,
        doc_title: str,
        user_id: str,
        session_id: str,
        version_seed: str,
        cfg_hash: str,
    ) -> List[StructuredChunk]:
        # Group strictly by sheet_name in order of appearance
        sheets_order: List[str] = []
        sheet_blocks: Dict[str, List[ContentBlock]] = {}
        for blk in blocks:
            s_name = blk.sheet_name or "Sheet1"
            if s_name not in sheet_blocks:
                sheets_order.append(s_name)
                sheet_blocks[s_name] = []
            sheet_blocks[s_name].append(blk)

        chunks: List[StructuredChunk] = []
        for s_idx, s_name in enumerate(sheets_order, start=1):
            s_blks = sheet_blocks[s_name]
            header_blk = next((b for b in s_blks if b.block_type == ContentBlockType.HEADING), None)
            header_text = header_blk.text.strip() if header_blk else ""
            row_blks = [b for b in s_blks if b is not header_blk]

            prefix = f"[Document: {doc_title} | Sheet: {s_name}]\n"
            if header_text:
                prefix += f"{header_text}\n"
            prefix_toks = self.token_counter.count_tokens(prefix)
            budget = max(30, self.config.target_tokens - prefix_toks)

            cur_rows: List[ContentBlock] = []
            cur_toks = 0

            def emit_sheet_chunk() -> None:
                nonlocal cur_rows, cur_toks
                if not cur_rows and not header_text:
                    return
                body = "\n".join(r.text.strip() for r in cur_rows)
                full_text = f"{prefix}{body}".strip()
                b_ids = ([header_blk.block_id] if header_blk else []) + [r.block_id for r in cur_rows]
                chunks.append(
                    self._make_chunk(
                        document_id=doc.document_id,
                        user_id=user_id,
                        session_id=session_id,
                        chunk_index=len(chunks),
                        text=full_text,
                        token_count=self.token_counter.count_tokens(full_text),
                        content_type="spreadsheet",
                        document_title=doc_title,
                        section=f"Sheet: {s_name}",
                        heading_context=f"Sheet: {s_name}",
                        heading_hierarchy=[s_name],
                        page_number=s_idx,
                        sheet_name=s_name,
                        source_block_ids=b_ids,
                        version_seed=version_seed,
                        cfg_hash=cfg_hash,
                        extra_meta={"sheet_name": s_name, "row_count": len(cur_rows)},
                    )
                )
                cur_rows = []
                cur_toks = 0

            for r_blk in row_blks:
                r_toks = self.token_counter.count_tokens(r_blk.text) + 1
                if cur_rows and cur_toks + r_toks > budget:
                    emit_sheet_chunk()
                cur_rows.append(r_blk)
                cur_toks += r_toks

            if cur_rows or (header_text and not any(c.sheet_name == s_name for c in chunks)):
                emit_sheet_chunk()

        return chunks

    # ------------------------------------------------------------------
    # Validation & Helpers
    # ------------------------------------------------------------------
    def validate_and_finalize_chunks(
        self,
        chunks: List[StructuredChunk],
        document_id: str,
        version_seed: str,
        cfg_hash: str,
    ) -> List[StructuredChunk]:
        """Ensure every chunk is non-empty, <= max_tokens, and has a deterministic ID."""
        finalized: List[StructuredChunk] = []
        for ch in chunks:
            clean_txt = ch.text.strip()
            if not clean_txt:
                continue
            toks = self.token_counter.count_tokens(clean_txt)
            if toks <= self.config.max_tokens:
                ch.token_count = toks
                ch.chunk_index = len(finalized)
                ch.chunk_id = f"chk_{document_id}_{version_seed[:6]}_{cfg_hash[:6]}_{ch.chunk_index:04d}"
                finalized.append(ch)
            else:
                # Safe split without silent truncation
                sub_pieces = self._split_text_by_tokens(clean_txt, self.config.max_tokens)
                for sp in sub_pieces:
                    sp_clean = sp.strip()
                    if not sp_clean:
                        continue
                    sp_toks = self.token_counter.count_tokens(sp_clean)
                    idx = len(finalized)
                    words = re.findall(r"[\u0900-\u097F\w]+", sp_clean)
                    finalized.append(
                        StructuredChunk(
                            chunk_id=f"chk_{document_id}_{version_seed[:6]}_{cfg_hash[:6]}_{idx:04d}",
                            document_id=ch.document_id,
                            user_id=ch.user_id,
                            session_id=ch.session_id,
                            chunk_index=idx,
                            text=sp_clean,
                            token_count=sp_toks,
                            char_count=len(sp_clean),
                            word_count=len(words),
                            content_type=ch.content_type,
                            document_title=ch.document_title,
                            chapter=ch.chapter,
                            section=ch.section,
                            parent_heading=ch.parent_heading,
                            heading_context=ch.heading_context,
                            heading_hierarchy=list(ch.heading_hierarchy),
                            page_number=ch.page_number,
                            page_range=ch.page_range,
                            slide_number=ch.slide_number,
                            sheet_name=ch.sheet_name,
                            source_block_ids=list(ch.source_block_ids),
                            overlap_with_prev=ch.overlap_with_prev,
                            overlap_token_count=ch.overlap_token_count,
                            language=ch.language,
                            domain=ch.domain,
                            metadata=dict(ch.metadata),
                        )
                    )
        return finalized

    @staticmethod
    def _make_chunk(
        document_id: str,
        user_id: str,
        session_id: str,
        chunk_index: int,
        text: str,
        token_count: int,
        content_type: str,
        document_title: str,
        section: str,
        page_number: int,
        source_block_ids: List[str],
        version_seed: str,
        cfg_hash: str,
        chapter: Optional[str] = None,
        parent_heading: Optional[str] = None,
        heading_context: str = "",
        heading_hierarchy: Optional[List[str]] = None,
        page_range: Optional[Tuple[int, int]] = None,
        slide_number: Optional[int] = None,
        sheet_name: Optional[str] = None,
        overlap_with_prev: bool = False,
        overlap_token_count: int = 0,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> StructuredChunk:
        words = re.findall(r"[\u0900-\u097F\w]+", text)
        return StructuredChunk(
            chunk_id=f"chk_{document_id}_{version_seed[:6]}_{cfg_hash[:6]}_{chunk_index:04d}",
            document_id=document_id,
            user_id=user_id,
            session_id=session_id,
            chunk_index=chunk_index,
            text=text,
            token_count=token_count,
            char_count=len(text),
            word_count=len(words),
            content_type=content_type,
            document_title=document_title,
            chapter=chapter,
            section=section,
            parent_heading=parent_heading,
            heading_context=heading_context,
            heading_hierarchy=heading_hierarchy or [],
            page_number=page_number,
            page_range=page_range,
            slide_number=slide_number,
            sheet_name=sheet_name,
            source_block_ids=source_block_ids,
            overlap_with_prev=overlap_with_prev,
            overlap_token_count=overlap_token_count,
            metadata=extra_meta or {},
        )
