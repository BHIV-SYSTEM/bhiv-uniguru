"""
Document Extractor for UniGuru Preprocessing Pipeline
=====================================================
Multi-format extraction engine supporting:
  - PDF: multi-page, scanned detection, password protection, corruption handling, table & layout extraction (PyMuPDF / fitz / PyPDF2)
  - DOCX: paragraph order, heading hierarchy detection, structured tables, metadata (zipfile + XML & python-docx)
  - PPTX: slide ordering, slide titles, shape text, slide tables (zipfile + XML)
  - TXT / Markdown: encoding safe, YAML frontmatter, headings
  - CSV / XLSX: row-column relationships, headers, sheet names (csv & pandas / zipfile openxml)
  - JSON / JSONL: structured transcript & web scrape parsing
Applies extraction quality checks, encoding sanitization, and structured status reporting.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.preprocessing.extraction_contract import (
    ContentBlock,
    ContentBlockType,
    ExtractedDocument,
    ExtractedPage,
    ExtractionStatus,
)

logger = logging.getLogger("uniguru.preprocessing.extractor")


class DocumentExtractor:
    """Enterprise-grade multi-format document text & metadata extraction engine."""

    SUPPORTED_EXTENSIONS = {
        ".pdf", ".docx", ".pptx", ".txt", ".text",
        ".md", ".markdown", ".csv", ".xlsx", ".json", ".jsonl"
    }

    @classmethod
    def extract(cls, file_path: str | Path) -> ExtractedDocument:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path.resolve()}")

        suffix = path.suffix.lower()
        stat = path.stat()
        file_size = stat.st_size

        # Deterministic document ID based on path and file size
        doc_id = f"doc_{uuid.uuid5(uuid.NAMESPACE_URL, str(path.resolve())).hex[:12]}"

        # Check unsupported format
        if suffix not in cls.SUPPORTED_EXTENSIONS:
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type=suffix.lstrip("."),
                file_size_bytes=file_size,
                title=path.stem.replace("_", " ").title(),
                status=ExtractionStatus.UNSUPPORTED_FORMAT,
                raw_text="",
                error=f"Unsupported document format '{suffix}' for {path.name}. Supported formats: {sorted(list(cls.SUPPORTED_EXTENSIONS))}",
                warnings=[f"File extension '{suffix}' is not recognized as a supported document type."],
            )

        # Dispatch by format
        try:
            if suffix == ".pdf":
                doc = cls._extract_pdf(path, doc_id, file_size)
            elif suffix == ".docx":
                doc = cls._extract_docx(path, doc_id, file_size)
            elif suffix == ".pptx":
                doc = cls._extract_pptx(path, doc_id, file_size)
            elif suffix in (".txt", ".text"):
                doc = cls._extract_txt(path, doc_id, file_size)
            elif suffix in (".md", ".markdown"):
                doc = cls._extract_markdown(path, doc_id, file_size)
            elif suffix == ".csv":
                doc = cls._extract_csv(path, doc_id, file_size)
            elif suffix == ".xlsx":
                doc = cls._extract_xlsx(path, doc_id, file_size)
            elif suffix in (".json", ".jsonl"):
                doc = cls._extract_json_or_transcript(path, doc_id, file_size)
            else:
                doc = ExtractedDocument(
                    document_id=doc_id,
                    file_name=path.name,
                    file_path=str(path.resolve()),
                    file_type=suffix.lstrip("."),
                    file_size_bytes=file_size,
                    title=path.stem.title(),
                    status=ExtractionStatus.UNSUPPORTED_FORMAT,
                    error=f"Unhandled format {suffix}",
                )

            # Apply extraction quality verification
            cls._apply_quality_checks(doc)
            return doc

        except Exception as exc:
            logger.exception(f"Unhandled exception extracting {path.name}: {exc}")
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type=suffix.lstrip("."),
                file_size_bytes=file_size,
                title=path.stem.replace("_", " ").title(),
                status=ExtractionStatus.FAILED,
                raw_text="",
                error=f"Extraction failure: {str(exc)}",
                warnings=["Document extraction terminated unexpectedly."],
            )

    # -------------------------------------------------------------------------
    # PDF Extraction (PyMuPDF / fitz / PyPDF2)
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_pdf(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        pages: List[ExtractedPage] = []
        blocks: List[ContentBlock] = []
        full_text_parts: List[str] = []
        warnings: List[str] = []
        is_scanned = False
        ocr_required = False
        pdf_meta: Dict[str, Any] = {}
        order_idx = 0

        # Try opening with PyMuPDF (fitz)
        try:
            import fitz
            try:
                pdf_doc = fitz.open(str(path))
            except Exception as e:
                err_str = str(e).lower()
                if "password" in err_str or "encrypted" in err_str:
                    return ExtractedDocument(
                        document_id=doc_id,
                        file_name=path.name,
                        file_path=str(path.resolve()),
                        file_type="pdf",
                        file_size_bytes=file_size,
                        title=path.stem.replace("_", " ").title(),
                        status=ExtractionStatus.PASSWORD_PROTECTED,
                        error="PDF is encrypted or password-protected.",
                        warnings=["Cannot extract content from password-protected PDF without credentials."],
                    )
                return ExtractedDocument(
                    document_id=doc_id,
                    file_name=path.name,
                    file_path=str(path.resolve()),
                    file_type="pdf",
                    file_size_bytes=file_size,
                    title=path.stem.replace("_", " ").title(),
                    status=ExtractionStatus.CORRUPTED,
                    error=f"Corrupted or invalid PDF file: {e}",
                    warnings=["PDF header or structure is unreadable."],
                )

            if pdf_doc.is_encrypted:
                return ExtractedDocument(
                    document_id=doc_id,
                    file_name=path.name,
                    file_path=str(path.resolve()),
                    file_type="pdf",
                    file_size_bytes=file_size,
                    title=path.stem.replace("_", " ").title(),
                    status=ExtractionStatus.PASSWORD_PROTECTED,
                    error="PDF is encrypted or password-protected.",
                )

            num_pages = len(pdf_doc)
            if num_pages == 0:
                return ExtractedDocument(
                    document_id=doc_id,
                    file_name=path.name,
                    file_path=str(path.resolve()),
                    file_type="pdf",
                    file_size_bytes=file_size,
                    title=path.stem.replace("_", " ").title(),
                    status=ExtractionStatus.EMPTY,
                    warnings=["PDF contains zero pages."],
                )

            pdf_meta = pdf_doc.metadata or {}
            total_chars = 0
            scanned_pages = 0

            for page_idx, page in enumerate(pdf_doc, start=1):
                page_text = page.get_text() or ""
                char_count = len(page_text.strip())
                total_chars += char_count

                if char_count < 20:
                    scanned_pages += 1

                page_blocks: List[ContentBlock] = []
                # Extract structural blocks
                raw_blocks = page.get_text("blocks")
                for b in raw_blocks:
                    b_text = b[4].strip() if len(b) > 4 else ""
                    if not b_text:
                        continue
                    # Detect headings
                    b_type = ContentBlockType.PARAGRAPH
                    h_level = None
                    if len(b_text) < 120 and (b_text.isupper() or re.match(r"^(?:chapter|section|\d+\.)", b_text, re.I)):
                        b_type = ContentBlockType.HEADING
                        h_level = 1 if b_text.isupper() else 2

                    c_block = ContentBlock(
                        block_id=f"{doc_id}_p{page_idx}_b{order_idx}",
                        block_type=b_type,
                        text=b_text,
                        page_number=page_idx,
                        heading_level=h_level,
                        order_index=order_idx,
                    )
                    page_blocks.append(c_block)
                    blocks.append(c_block)
                    order_idx += 1

                pages.append(ExtractedPage(page_number=page_idx, raw_text=page_text, char_count=char_count, blocks=page_blocks))
                full_text_parts.append(page_text)

            avg_chars = total_chars / max(1, num_pages)
            if avg_chars < 30 and num_pages > 0:
                is_scanned = True
                ocr_required = True
                warnings.append("Document appears to be scanned or image-only (low character density). OCR is required for full extraction.")

            full_text = "\n\n".join(full_text_parts).strip()
            title = (pdf_meta.get("title") or "").strip() or path.stem.replace("_", " ").title()

            status = ExtractionStatus.OCR_REQUIRED if (is_scanned and not full_text) else (
                ExtractionStatus.PARTIAL if (is_scanned and full_text) else (
                    ExtractionStatus.EMPTY if not full_text else ExtractionStatus.SUCCESS
                )
            )

            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="pdf",
                file_size_bytes=file_size,
                title=title,
                status=status,
                pages=pages,
                blocks=blocks,
                raw_text=full_text,
                is_scanned=is_scanned,
                ocr_required=ocr_required,
                warnings=warnings,
                metadata={
                    "author": pdf_meta.get("author", "Unknown"),
                    "producer": pdf_meta.get("producer", "Unknown"),
                    "total_pages": num_pages,
                    "avg_chars_per_page": round(avg_chars, 2),
                },
            )

        except ImportError:
            # Fallback PyPDF2
            import PyPDF2
            with open(path, "rb") as f:
                try:
                    reader = PyPDF2.PdfReader(f)
                    if reader.is_encrypted:
                        return ExtractedDocument(
                            document_id=doc_id,
                            file_name=path.name,
                            file_path=str(path.resolve()),
                            file_type="pdf",
                            file_size_bytes=file_size,
                            title=path.stem.title(),
                            status=ExtractionStatus.PASSWORD_PROTECTED,
                            error="PDF is encrypted.",
                        )
                    num_pages = len(reader.pages)
                    for page_idx, p in enumerate(reader.pages, start=1):
                        txt = p.extract_text() or ""
                        pages.append(ExtractedPage(page_number=page_idx, raw_text=txt, char_count=len(txt.strip())))
                        full_text_parts.append(txt)
                except Exception as exc:
                    return ExtractedDocument(
                        document_id=doc_id,
                        file_name=path.name,
                        file_path=str(path.resolve()),
                        file_type="pdf",
                        file_size_bytes=file_size,
                        title=path.stem.title(),
                        status=ExtractionStatus.CORRUPTED,
                        error=f"Corrupted PDF: {exc}",
                    )

            full_text = "\n\n".join(full_text_parts).strip()
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="pdf",
                file_size_bytes=file_size,
                title=path.stem.title(),
                status=ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY,
                pages=pages,
                raw_text=full_text,
            )

    # -------------------------------------------------------------------------
    # DOCX Extraction (Preserving Paragraph Order, Headings & Tables)
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_docx(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        blocks: List[ContentBlock] = []
        raw_parts: List[str] = []
        warnings: List[str] = []
        seen_texts: set[str] = set()
        order_idx = 0
        table_count = 0
        heading_count = 0
        textbox_count = 0
        header_footer_count = 0
        embedded_images_count = 0

        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

        def _append_block(
            text: str,
            block_type: ContentBlockType = ContentBlockType.PARAGRAPH,
            heading_level: Optional[int] = None,
            metadata: Optional[Dict[str, Any]] = None,
            raw_prefix: Optional[str] = None,
        ) -> None:
            nonlocal order_idx
            cleaned = text.strip()
            if not cleaned or cleaned in seen_texts:
                return
            seen_texts.add(cleaned)
            blocks.append(
                ContentBlock(
                    block_id=f"{doc_id}_b{order_idx}",
                    block_type=block_type,
                    text=cleaned,
                    page_number=1,
                    heading_level=heading_level,
                    metadata=metadata or {},
                    order_index=order_idx,
                )
            )
            raw_parts.append(f"{raw_prefix}{cleaned}" if raw_prefix else cleaned)
            order_idx += 1

        try:
            with zipfile.ZipFile(path) as z_probe:
                embedded_images_count = sum(
                    1 for name in z_probe.namelist() if name.startswith("word/media/") and not name.endswith("/")
                )
        except Exception:
            embedded_images_count = 0

        try:
            import docx
            doc = docx.Document(str(path))
            for p in doc.paragraphs:
                txt = p.text.strip()
                if not txt:
                    continue
                style_name = (p.style.name or "").lower() if p.style else ""
                b_type = ContentBlockType.HEADING if "heading" in style_name else ContentBlockType.PARAGRAPH
                h_level = 1 if "heading 1" in style_name else (2 if "heading 2" in style_name else (3 if "heading 3" in style_name else None))
                if b_type == ContentBlockType.HEADING:
                    heading_count += 1
                _append_block(txt, block_type=b_type, heading_level=h_level)

            for t_idx, table in enumerate(doc.tables, start=1):
                table_count += 1
                table_rows = []
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells]
                    if any(row_cells):
                        table_rows.append(" | ".join(row_cells))
                table_text = "\n".join(table_rows)
                if table_text and table_text not in seen_texts:
                    seen_texts.add(table_text)
                    blocks.append(
                        ContentBlock(
                            block_id=f"{doc_id}_t{t_idx}_b{order_idx}",
                            block_type=ContentBlockType.TABLE,
                            text=table_text,
                            page_number=1,
                            metadata={"table_index": t_idx, "rows": len(table_rows)},
                            order_index=order_idx,
                        )
                    )
                    raw_parts.append(f"[Table {t_idx}]\n{table_text}")
                    order_idx += 1

            # Headers and footers across sections (deduped)
            for section in getattr(doc, "sections", []):
                for hf_label, hf in (("header", getattr(section, "header", None)), ("footer", getattr(section, "footer", None))):
                    if hf is None:
                        continue
                    for p in getattr(hf, "paragraphs", []):
                        txt = p.text.strip()
                        if txt and txt not in seen_texts:
                            header_footer_count += 1
                            _append_block(txt, metadata={"region": hf_label})
                    for tbl in getattr(hf, "tables", []):
                        hf_rows = []
                        for row in tbl.rows:
                            row_cells = [cell.text.strip() for cell in row.cells]
                            if any(row_cells):
                                hf_rows.append(" | ".join(row_cells))
                        hf_table_text = "\n".join(hf_rows)
                        if hf_table_text and hf_table_text not in seen_texts:
                            header_footer_count += 1
                            _append_block(hf_table_text, block_type=ContentBlockType.TABLE, metadata={"region": hf_label})

            # Textboxes (w:txbxContent) inside body, headers, and footers
            xml_elements = [doc.element.body]
            for section in getattr(doc, "sections", []):
                for hf in (getattr(section, "header", None), getattr(section, "footer", None)):
                    if hf is not None and getattr(hf, "_element", None) is not None:
                        xml_elements.append(hf._element)
            for el in xml_elements:
                if el is None:
                    continue
                for txbx in el.iter(f"{{{w_ns}}}txbxContent"):
                    for p_el in txbx.iter(f"{{{w_ns}}}p"):
                        t_parts = [t.text for t in p_el.iter(f"{{{w_ns}}}t") if t.text]
                        tb_text = "".join(t_parts).strip()
                        if tb_text and tb_text not in seen_texts:
                            textbox_count += 1
                            _append_block(tb_text, metadata={"region": "textbox"})

        except Exception as exc:
            # Fallback directly using zipfile + XML
            logger.info(f"python-docx failed or unavailable, fallback to XML: {exc}")
            try:
                with zipfile.ZipFile(path) as z:
                    xml_names = ["word/document.xml"]
                    xml_names.extend(
                        sorted(n for n in z.namelist() if re.match(r"^word/(header|footer)\d*\.xml$", n))
                    )
                    for xml_name in xml_names:
                        if xml_name not in z.namelist():
                            continue
                        try:
                            root = ET.fromstring(z.read(xml_name))
                        except ET.ParseError as xml_err:
                            if xml_name == "word/document.xml":
                                raise xml_err
                            warnings.append(f"Skipped malformed XML part '{xml_name}': {xml_err}")
                            continue
                        region = "body" if xml_name == "word/document.xml" else ("header" if "header" in xml_name else "footer")
                        for p in root.iter(f"{{{w_ns}}}p"):
                            texts = [t.text for t in p.iter(f"{{{w_ns}}}t") if t.text]
                            if texts:
                                p_txt = "".join(texts).strip()
                                if p_txt and p_txt not in seen_texts:
                                    if region != "body":
                                        header_footer_count += 1
                                    _append_block(p_txt, metadata={"region": region})
            except Exception as z_err:
                return ExtractedDocument(
                    document_id=doc_id,
                    file_name=path.name,
                    file_path=str(path.resolve()),
                    file_type="docx",
                    file_size_bytes=file_size,
                    title=path.stem.title(),
                    status=ExtractionStatus.CORRUPTED,
                    error=f"Corrupted DOCX archive: {z_err}",
                )

        full_text = "\n\n".join(raw_parts).strip()
        if not full_text and embedded_images_count > 0:
            warnings.append(
                f"DOCX contains {embedded_images_count} embedded image(s) with no extractable text; OCR is not enabled."
            )
        status = ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="docx",
            file_size_bytes=file_size,
            title=path.stem.replace("_", " ").title(),
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=full_text, char_count=len(full_text), blocks=blocks)],
            blocks=blocks,
            raw_text=full_text,
            warnings=warnings,
            metadata={
                "headings_detected": heading_count,
                "tables_extracted": table_count,
                "headers_footers_extracted": header_footer_count,
                "textboxes_extracted": textbox_count,
                "embedded_images_count": embedded_images_count,
            },
        )

    # -------------------------------------------------------------------------
    # PPTX Extraction (Preserving Slide Order, Titles, Shapes & Tables)
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_pptx(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        blocks: List[ContentBlock] = []
        pages: List[ExtractedPage] = []
        full_text_parts: List[str] = []
        warnings: List[str] = []
        order_idx = 0

        try:
            with zipfile.ZipFile(path) as z:
                # Find all slide xml files
                slide_files = [f for f in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml", f)]
                # Sort naturally by slide number
                slide_files.sort(key=lambda s: int(re.search(r"\d+", s).group(0)))

                if not slide_files:
                    return ExtractedDocument(
                        document_id=doc_id,
                        file_name=path.name,
                        file_path=str(path.resolve()),
                        file_type="pptx",
                        file_size_bytes=file_size,
                        title=path.stem.title(),
                        status=ExtractionStatus.EMPTY,
                        warnings=["Presentation archive contains zero slide files."],
                    )

                ns = {
                    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
                    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
                }

                for slide_idx, slide_path in enumerate(slide_files, start=1):
                    xml_content = z.read(slide_path)
                    root = ET.fromstring(xml_content)
                    slide_texts: List[str] = []
                    slide_blocks: List[ContentBlock] = []

                    # Extract text from shapes
                    for sp in root.iter(f"{{{ns['p']}}}sp"):
                        shape_texts = [t.text for t in sp.iter(f"{{{ns['a']}}}t") if t.text]
                        if shape_texts:
                            shape_str = " ".join(shape_texts).strip()
                            if shape_str:
                                is_title = len(slide_texts) == 0
                                b_type = ContentBlockType.HEADING if is_title else ContentBlockType.SLIDE
                                c_block = ContentBlock(
                                    block_id=f"{doc_id}_s{slide_idx}_b{order_idx}",
                                    block_type=b_type,
                                    text=shape_str,
                                    slide_number=slide_idx,
                                    section=f"Slide {slide_idx}",
                                    order_index=order_idx,
                                )
                                slide_blocks.append(c_block)
                                blocks.append(c_block)
                                slide_texts.append(shape_str)
                                order_idx += 1

                    # Extract text from tables
                    for tbl in root.iter(f"{{{ns['a']}}}tbl"):
                        tbl_rows = []
                        for tr in tbl.iter(f"{{{ns['a']}}}tr"):
                            row_cells = ["".join(t.text for t in tc.iter(f"{{{ns['a']}}}t") if t.text).strip() for tc in tr.iter(f"{{{ns['a']}}}tc")]
                            if any(row_cells):
                                tbl_rows.append(" | ".join(row_cells))
                        if tbl_rows:
                            tbl_str = "\n".join(tbl_rows)
                            t_block = ContentBlock(
                                block_id=f"{doc_id}_s{slide_idx}_tbl_{order_idx}",
                                block_type=ContentBlockType.TABLE,
                                text=tbl_str,
                                slide_number=slide_idx,
                                section=f"Slide {slide_idx}",
                                order_index=order_idx,
                            )
                            slide_blocks.append(t_block)
                            blocks.append(t_block)
                            slide_texts.append(f"[Table]\n{tbl_str}")
                            order_idx += 1

                    slide_raw = "\n".join(slide_texts)
                    pages.append(ExtractedPage(page_number=slide_idx, raw_text=slide_raw, char_count=len(slide_raw), blocks=slide_blocks))
                    full_text_parts.append(f"--- Slide {slide_idx} ---\n{slide_raw}")

        except zipfile.BadZipFile:
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="pptx",
                file_size_bytes=file_size,
                title=path.stem.title(),
                status=ExtractionStatus.CORRUPTED,
                error="Invalid or corrupted PPTX archive.",
            )
        except Exception as exc:
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="pptx",
                file_size_bytes=file_size,
                title=path.stem.title(),
                status=ExtractionStatus.FAILED,
                error=f"PPTX extraction error: {exc}",
            )

        full_text = "\n\n".join(full_text_parts).strip()
        status = ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="pptx",
            file_size_bytes=file_size,
            title=path.stem.replace("_", " ").title(),
            status=status,
            pages=pages,
            blocks=blocks,
            raw_text=full_text,
            warnings=warnings,
            metadata={"slide_count": len(pages)},
        )

    # -------------------------------------------------------------------------
    # Spreadsheet Extraction (CSV & XLSX with Multi-Sheet & Row-Column Support)
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_csv(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        blocks: List[ContentBlock] = []
        raw_lines: List[str] = []
        order_idx = 0
        total_rows = 0

        try:
            # Detect encoding safely
            raw_bytes = path.read_bytes()
            text = raw_bytes.decode("utf-8", errors="replace")
            reader = csv.reader(text.splitlines())
            headers: Optional[List[str]] = None

            for r_idx, row in enumerate(reader, start=1):
                clean_row = [c.strip() for c in row]
                if not any(clean_row):
                    continue
                total_rows += 1
                if headers is None:
                    headers = clean_row
                    h_block = ContentBlock(
                        block_id=f"{doc_id}_header",
                        block_type=ContentBlockType.HEADING,
                        text=" | ".join(headers),
                        page_number=1,
                        sheet_name="Sheet1",
                        order_index=order_idx,
                    )
                    blocks.append(h_block)
                    raw_lines.append(f"Headers: {' | '.join(headers)}")
                    order_idx += 1
                    continue

                row_dict = dict(zip(headers, clean_row))
                row_str = " | ".join(f"{k}: {v}" for k, v in row_dict.items() if v)
                b = ContentBlock(
                    block_id=f"{doc_id}_r{r_idx}",
                    block_type=ContentBlockType.SPREADSHEET_ROW,
                    text=row_str,
                    page_number=1,
                    sheet_name="Sheet1",
                    metadata={"row_index": r_idx, "data": row_dict},
                    order_index=order_idx,
                )
                blocks.append(b)
                raw_lines.append(row_str)
                order_idx += 1

        except Exception as exc:
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="csv",
                file_size_bytes=file_size,
                title=path.stem.title(),
                status=ExtractionStatus.FAILED,
                error=f"CSV parsing error: {exc}",
            )

        full_text = "\n".join(raw_lines).strip()
        status = ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="csv",
            file_size_bytes=file_size,
            title=path.stem.replace("_", " ").title(),
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=full_text, char_count=len(full_text), blocks=blocks)],
            blocks=blocks,
            raw_text=full_text,
            metadata={"row_count": total_rows, "column_count": len(headers) if headers else 0},
        )

    @classmethod
    def _extract_xlsx(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        """Extract multi-sheet XLSX spreadsheets preserving row-column structure via zipfile openxml directly or pandas."""
        blocks: List[ContentBlock] = []
        raw_sections: List[str] = []
        order_idx = 0
        sheet_names: List[str] = []

        try:
            with zipfile.ZipFile(path) as z:
                # 1. Read shared strings
                shared_strings = []
                if "xl/sharedStrings.xml" in z.namelist():
                    ss_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                    for si in ss_root.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                        t = si.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                        if t is not None and t.text:
                            shared_strings.append(t.text.strip())
                        else:
                            # Concatenate formatted runs
                            runs = [r.text for r in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") if r.text]
                            shared_strings.append("".join(runs).strip())

                # 2. Read workbook.xml to get sheet names
                sheet_names_map = {}
                if "xl/workbook.xml" in z.namelist():
                    wb_root = ET.fromstring(z.read("xl/workbook.xml"))
                    sheets_el = wb_root.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheets")
                    if sheets_el is not None:
                        for s in sheets_el.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet"):
                            s_name = s.attrib.get("name", "Sheet")
                            r_id = s.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                            sheet_names.append(s_name)

                # 3. Read worksheets
                sheet_files = sorted([f for f in z.namelist() if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")])
                for idx, sf in enumerate(sheet_files, start=1):
                    s_name = sheet_names[idx - 1] if idx - 1 < len(sheet_names) else f"Sheet{idx}"
                    ws_root = ET.fromstring(z.read(sf))
                    sheet_data = ws_root.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheetData")
                    if sheet_data is None:
                        continue

                    raw_sections.append(f"=== Sheet: {s_name} ===")
                    sheet_rows = []
                    headers = None

                    for r in sheet_data.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
                        row_vals = []
                        for c in r.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                            t_attr = c.attrib.get("t")
                            v_el = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                            if v_el is not None and v_el.text:
                                val = v_el.text
                                if t_attr == "s":
                                    idx_val = int(val)
                                    val = shared_strings[idx_val] if idx_val < len(shared_strings) else val
                                row_vals.append(str(val))
                        if any(row_vals):
                            if headers is None:
                                headers = row_vals
                                h_block = ContentBlock(
                                    block_id=f"{doc_id}_{s_name}_h",
                                    block_type=ContentBlockType.HEADING,
                                    text=f"Sheet '{s_name}' Headers: {' | '.join(headers)}",
                                    page_number=idx,
                                    sheet_name=s_name,
                                    order_index=order_idx,
                                )
                                blocks.append(h_block)
                                raw_sections.append(" | ".join(headers))
                                order_idx += 1
                            else:
                                r_str = " | ".join(row_vals)
                                r_block = ContentBlock(
                                    block_id=f"{doc_id}_{s_name}_r{len(sheet_rows)+1}",
                                    block_type=ContentBlockType.SPREADSHEET_ROW,
                                    text=r_str,
                                    page_number=idx,
                                    sheet_name=s_name,
                                    order_index=order_idx,
                                )
                                blocks.append(r_block)
                                raw_sections.append(r_str)
                                order_idx += 1
                            sheet_rows.append(row_vals)

        except Exception as exc:
            logger.info(f"OpenXML XLSX parsing failed: {exc}")
            return ExtractedDocument(
                document_id=doc_id,
                file_name=path.name,
                file_path=str(path.resolve()),
                file_type="xlsx",
                file_size_bytes=file_size,
                title=path.stem.title(),
                status=ExtractionStatus.CORRUPTED,
                error=f"Corrupted XLSX file: {exc}",
            )

        full_text = "\n\n".join(raw_sections).strip()
        status = ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="xlsx",
            file_size_bytes=file_size,
            title=path.stem.replace("_", " ").title(),
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=full_text, char_count=len(full_text), blocks=blocks)],
            blocks=blocks,
            raw_text=full_text,
            metadata={"sheets": sheet_names, "total_blocks": len(blocks)},
        )

    # -------------------------------------------------------------------------
    # TXT & Markdown Extraction
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_txt(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        raw_bytes = path.read_bytes()
        raw = raw_bytes.decode("utf-8", errors="replace").strip()
        # Normalize newlines
        normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
        blocks = []
        for idx, para in enumerate(normalized.split("\n\n")):
            p_clean = para.strip()
            if p_clean:
                blocks.append(
                    ContentBlock(
                        block_id=f"{doc_id}_p{idx}",
                        block_type=ContentBlockType.PARAGRAPH,
                        text=p_clean,
                        page_number=1,
                        order_index=idx,
                    )
                )

        status = ExtractionStatus.SUCCESS if raw else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="txt",
            file_size_bytes=file_size,
            title=path.stem.replace("_", " ").title(),
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=raw, char_count=len(raw), blocks=blocks)],
            blocks=blocks,
            raw_text=raw,
            metadata={},
        )

    @classmethod
    def _extract_markdown(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        raw = path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        meta = {}
        content = raw
        blocks: List[ContentBlock] = []

        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) >= 3:
                header = parts[1]
                content = parts[2].strip()
                for line in header.strip().splitlines():
                    if ":" in line:
                        k, v = line.split(":", 1)
                        meta[k.strip().lower()] = v.strip()

        order_idx = 0
        for para in content.split("\n\n"):
            p_clean = para.strip()
            if not p_clean:
                continue
            b_type = ContentBlockType.HEADING if p_clean.startswith("#") else ContentBlockType.PARAGRAPH
            h_level = len(re.match(r"^#+", p_clean).group(0)) if b_type == ContentBlockType.HEADING else None
            clean_text = p_clean.lstrip("#").strip() if b_type == ContentBlockType.HEADING else p_clean
            blocks.append(
                ContentBlock(
                    block_id=f"{doc_id}_b{order_idx}",
                    block_type=b_type,
                    text=clean_text,
                    page_number=1,
                    heading_level=h_level,
                    order_index=order_idx,
                )
            )
            order_idx += 1

        title = meta.get("title") or path.stem.replace("_", " ").title()
        status = ExtractionStatus.SUCCESS if content else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="md",
            file_size_bytes=file_size,
            title=title,
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=content, char_count=len(content), blocks=blocks)],
            blocks=blocks,
            raw_text=content,
            metadata=meta,
        )

    # -------------------------------------------------------------------------
    # JSON & Transcript Extraction
    # -------------------------------------------------------------------------
    @classmethod
    def _extract_json_or_transcript(cls, path: Path, doc_id: str, file_size: int) -> ExtractedDocument:
        raw_str = path.read_bytes().decode("utf-8", errors="replace")
        text_parts = []
        blocks = []
        title = path.stem.replace("_", " ").title()
        meta = {}
        order_idx = 0

        if path.suffix.lower() == ".jsonl":
            for line in raw_str.splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        t = obj.get("text") or obj.get("content") or obj.get("transcript") or ""
                        if t:
                            t_str = str(t).strip()
                            text_parts.append(t_str)
                            blocks.append(
                                ContentBlock(
                                    block_id=f"{doc_id}_b{order_idx}",
                                    block_type=ContentBlockType.PARAGRAPH,
                                    text=t_str,
                                    page_number=1,
                                    order_index=order_idx,
                                )
                            )
                            order_idx += 1
                except Exception:
                    pass
        else:
            try:
                data = json.loads(raw_str)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            t = item.get("text") or item.get("content") or item.get("transcript")
                            if t:
                                t_str = str(t).strip()
                                text_parts.append(t_str)
                                blocks.append(
                                    ContentBlock(
                                        block_id=f"{doc_id}_b{order_idx}",
                                        block_type=ContentBlockType.PARAGRAPH,
                                        text=t_str,
                                        page_number=1,
                                        order_index=order_idx,
                                    )
                                )
                                order_idx += 1
                elif isinstance(data, dict):
                    title = data.get("title") or title
                    t = data.get("content") or data.get("text") or data.get("body") or data.get("article")
                    if t:
                        t_str = str(t).strip()
                        text_parts.append(t_str)
                        blocks.append(
                            ContentBlock(
                                block_id=f"{doc_id}_b{order_idx}",
                                block_type=ContentBlockType.PARAGRAPH,
                                text=t_str,
                                page_number=1,
                                order_index=order_idx,
                            )
                        )
                    for k, v in data.items():
                        if k not in ("content", "text", "body", "article") and isinstance(v, (str, int, float, bool)):
                            meta[k] = v
            except Exception as e:
                logger.warning(f"Could not parse JSON in {path.name}: {e}")

        full_text = "\n\n".join(text_parts).strip()
        status = ExtractionStatus.SUCCESS if full_text else ExtractionStatus.EMPTY
        return ExtractedDocument(
            document_id=doc_id,
            file_name=path.name,
            file_path=str(path.resolve()),
            file_type="json",
            file_size_bytes=file_size,
            title=title,
            status=status,
            pages=[ExtractedPage(page_number=1, raw_text=full_text, char_count=len(full_text), blocks=blocks)],
            blocks=blocks,
            raw_text=full_text,
            metadata=meta,
        )

    # -------------------------------------------------------------------------
    # Extraction Quality Checks
    # -------------------------------------------------------------------------
    @classmethod
    def _apply_quality_checks(cls, doc: ExtractedDocument) -> None:
        """Lightweight extraction validation for corruption, excessive repeats, and character anomalies."""
        text = doc.raw_text

        # 1. Check for empty extraction on non-zero file
        if not text and doc.file_size_bytes > 500 and doc.status == ExtractionStatus.SUCCESS:
            doc.status = ExtractionStatus.PARTIAL
            doc.warnings.append("Document is non-empty on disk, but text extraction yielded 0 characters.")

        # 2. Check for replacement character encoding corruption
        replacement_count = text.count("\ufffd")
        if replacement_count > 5:
            doc.warnings.append(f"Detected {replacement_count} Unicode replacement characters (possible encoding corruption).")

        # 3. Check for excessive repetitive text (e.g. infinite loop watermark)
        words = text.split()
        if len(words) > 50:
            sample = words[:100]
            unique_ratio = len(set(sample)) / len(sample)
            if unique_ratio < 0.15:
                doc.warnings.append("Suspiciously high word repetition detected in extracted text.")

        # 4. Check for page-block coherence
        if doc.pages and not doc.blocks and text:
            # Generate default paragraph blocks from text
            for idx, para in enumerate(text.split("\n\n")):
                p_c = para.strip()
                if p_c:
                    doc.blocks.append(
                        ContentBlock(
                            block_id=f"{doc.document_id}_b{idx}",
                            block_type=ContentBlockType.PARAGRAPH,
                            text=p_c,
                            page_number=1,
                            order_index=idx,
                        )
                    )
