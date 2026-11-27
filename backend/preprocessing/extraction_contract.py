"""
Unified Document Extraction Contract
====================================
Standardized data structures for document ingestion and text extraction across
all academic and research document formats:
  - Status tracking (SUCCESS, PARTIAL, EMPTY, UNSUPPORTED_FORMAT, CORRUPTED, OCR_REQUIRED, PASSWORD_PROTECTED, FAILED)
  - ContentBlock modeling (PARAGRAPH, HEADING, TABLE, SLIDE, SPREADSHEET_ROW, CODE)
  - Page & slide provenance metadata
  - Strict serialization methods
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ExtractionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    EMPTY = "EMPTY"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    CORRUPTED = "CORRUPTED"
    OCR_REQUIRED = "OCR_REQUIRED"
    PASSWORD_PROTECTED = "PASSWORD_PROTECTED"
    FAILED = "FAILED"


class ContentBlockType(str, Enum):
    PARAGRAPH = "PARAGRAPH"
    HEADING = "HEADING"
    TABLE = "TABLE"
    SLIDE = "SLIDE"
    SPREADSHEET_ROW = "SPREADSHEET_ROW"
    CODE = "CODE"
    LIST_ITEM = "LIST_ITEM"


@dataclass
class ContentBlock:
    """A granular structural content block (paragraph, heading, table, slide, or spreadsheet row)."""
    block_id: str
    block_type: ContentBlockType
    text: str
    page_number: Optional[int] = None
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    section: Optional[str] = None
    heading_level: Optional[int] = None
    order_index: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "block_id": self.block_id,
            "block_type": self.block_type.value if isinstance(self.block_type, ContentBlockType) else str(self.block_type),
            "text": self.text,
            "page_number": self.page_number,
            "slide_number": self.slide_number,
            "sheet_name": self.sheet_name,
            "section": self.section,
            "heading_level": self.heading_level,
            "order_index": self.order_index,
            "metadata": self.metadata,
        }


@dataclass
class ExtractedPage:
    """Page-level representation preserving physical page text and boundary metadata."""
    page_number: int
    raw_text: str
    char_count: int
    blocks: List[ContentBlock] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "page_number": self.page_number,
            "raw_text": self.raw_text,
            "char_count": self.char_count,
            "blocks": [b.to_dict() for b in self.blocks],
        }


@dataclass
class ExtractedDocument:
    """Standardized multi-format extracted document record."""
    document_id: str
    file_name: str
    file_path: str
    file_type: str
    file_size_bytes: int
    title: str
    status: ExtractionStatus = ExtractionStatus.SUCCESS
    pages: List[ExtractedPage] = field(default_factory=list)
    blocks: List[ContentBlock] = field(default_factory=list)
    raw_text: str = ""
    is_scanned: bool = False
    ocr_required: bool = False
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def char_count(self) -> int:
        return len(self.raw_text)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "file_name": self.file_name,
            "file_path": self.file_path,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "title": self.title,
            "status": self.status.value if isinstance(self.status, ExtractionStatus) else str(self.status),
            "page_count": len(self.pages),
            "block_count": len(self.blocks),
            "char_count": self.char_count,
            "raw_text": self.raw_text,
            "is_scanned": self.is_scanned,
            "ocr_required": self.ocr_required,
            "warnings": self.warnings,
            "error": self.error,
            "metadata": self.metadata,
        }
