"""
UniGuru Structured Chunking Contract & Centralized Configuration
================================================================
Defines centralized token-budgeted chunking configuration aligned with
the active embedding model (`sentence-transformers/all-MiniLM-L6-v2`:
max_seq_length=256, 2 special tokens [CLS]/[SEP] -> 254 max content tokens)
and the structured `StructuredChunk` data model.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ChunkingConfig:
    """
    Centralized configuration for structure-aware, token-budgeted document chunking.
    Default limits are derived from `sentence-transformers/all-MiniLM-L6-v2`
    (max_seq_length=256, 2 special tokens -> 254 usable content tokens).
    """

    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_max_seq_length: int = 256
    special_tokens_count: int = 2
    # Safe content token ceiling strictly below (256 - 2 = 254) to prevent silent truncation
    max_tokens: int = 240
    target_tokens: int = 180
    min_tokens: int = 30
    overlap_tokens: int = 32
    merge_short_sections: bool = True
    repeat_table_headers: bool = True
    preserve_code_blocks: bool = True
    version: str = "2.2.0"

    def __post_init__(self) -> None:
        usable_limit = self.model_max_seq_length - self.special_tokens_count
        if self.max_tokens > usable_limit:
            raise ValueError(
                f"max_tokens ({self.max_tokens}) cannot exceed embedding model usable limit "
                f"({usable_limit} = {self.model_max_seq_length} - {self.special_tokens_count})."
            )
        if self.target_tokens > self.max_tokens:
            raise ValueError(f"target_tokens ({self.target_tokens}) cannot exceed max_tokens ({self.max_tokens}).")
        if self.overlap_tokens >= self.target_tokens:
            raise ValueError(f"overlap_tokens ({self.overlap_tokens}) must be less than target_tokens ({self.target_tokens}).")
        if self.min_tokens < 0 or self.min_tokens > self.target_tokens:
            raise ValueError(f"min_tokens ({self.min_tokens}) must be between 0 and target_tokens ({self.target_tokens}).")

    @property
    def usable_model_tokens(self) -> int:
        return self.model_max_seq_length - self.special_tokens_count

    @property
    def config_hash(self) -> str:
        """Deterministic hash of chunking parameters so config changes invalidate stale chunk IDs."""
        payload = json.dumps(
            {
                "model": self.embedding_model_name,
                "max_tokens": self.max_tokens,
                "target_tokens": self.target_tokens,
                "min_tokens": self.min_tokens,
                "overlap_tokens": self.overlap_tokens,
                "merge_short_sections": self.merge_short_sections,
                "repeat_table_headers": self.repeat_table_headers,
                "preserve_code_blocks": self.preserve_code_blocks,
                "version": self.version,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]


@dataclass
class StructuredChunk:
    """
    Retrieval-ready, structure-aware document chunk with full provenance,
    heading context, token count, and ownership isolation metadata.
    """

    chunk_id: str
    document_id: str
    chunk_index: int
    text: str
    token_count: int
    char_count: int
    word_count: int
    content_type: str  # "prose", "table", "code", "slide", "spreadsheet"
    document_title: str
    user_id: str = "default_user"
    session_id: str = "default_session"
    chapter: Optional[str] = None
    section: str = "General"
    parent_heading: Optional[str] = None
    heading_context: str = ""
    heading_hierarchy: List[str] = field(default_factory=list)
    page_number: int = 1
    page_range: Optional[Tuple[int, int]] = None
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    source_block_ids: List[str] = field(default_factory=list)
    overlap_with_prev: bool = False
    overlap_token_count: int = 0
    language: str = "multilingual"
    domain: str = "user_uploaded"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
