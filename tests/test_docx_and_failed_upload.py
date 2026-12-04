"""
Regression tests for DOCX extraction (paragraphs, tables, headers/footers,
textboxes, empty/image-only, malformed) and failed-upload protection across
frontend ChatContainer and backend /chat/upload + /chat/new.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path
from unittest import mock

import docx
import numpy as np
import pytest
from fastapi.testclient import TestClient

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
for _p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backend.preprocessing.extraction_contract import ExtractionStatus  # noqa: E402
from backend.preprocessing.extractor import DocumentExtractor  # noqa: E402
from backend.retrieval.document_rag_manager import DocumentRAGManager  # noqa: E402
from backend.retrieval.document_store import DocumentMetadataStore  # noqa: E402


class _StubEmbedder:
    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
        vecs = []
        for idx, t in enumerate(texts):
            v = np.zeros(8, dtype=np.float32)
            v[idx % 8] = 1.0
            v[0] += float(len(t) % 7) * 0.1
            if normalize_embeddings:
                norm = np.linalg.norm(v)
                if norm > 0:
                    v = v / norm
            vecs.append(v)
        return np.array(vecs, dtype=np.float32)


def _make_docx_bytes(
    paragraphs: list[str] | None = None,
    table_rows: list[list[str]] | None = None,
    header_text: str | None = None,
    footer_text: str | None = None,
    textbox_text: str | None = None,
    add_dummy_media: bool = False,
) -> bytes:
    d = docx.Document()
    for p in (paragraphs or []):
        d.add_paragraph(p)
    if table_rows:
        tbl = d.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_i, row in enumerate(table_rows):
            for c_i, val in enumerate(row):
                tbl.cell(r_i, c_i).text = val
    if header_text:
        d.sections[0].header.paragraphs[0].text = header_text
    if footer_text:
        d.sections[0].footer.paragraphs[0].text = footer_text
    if textbox_text:
        txbx_xml = (
            '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:r><w:pict><v:shape xmlns:v='urn:schemas-microsoft-com:vml'>"
            "<v:textbox><w:txbxContent><w:p><w:r>"
            f"<w:t>{textbox_text}</w:t>"
            "</w:r></w:p></w:txbxContent></v:textbox>"
            "</v:shape></w:pict></w:r></w:p>"
        )
        from docx.oxml import parse_xml
        d.element.body.append(parse_xml(txbx_xml))

    buf = io.BytesIO()
    d.save(buf)
    raw = buf.getvalue()
    if add_dummy_media:
        buf2 = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zin, zipfile.ZipFile(buf2, "w") as zout:
            for item in zin.infolist():
                zout.writestr(item, zin.read(item.filename))
            zout.writestr("word/media/image1.png", b"\x89PNG\r\n\x1a\n")
        raw = buf2.getvalue()
    return raw


def test_1_successful_docx_extraction(tmp_path: Path) -> None:
    p = tmp_path / "proposal.docx"
    p.write_bytes(_make_docx_bytes(paragraphs=["UniGuru Image Learning Feature Proposal", "Supports visual flashcards."]))
    doc = DocumentExtractor.extract(p)
    assert doc.status == ExtractionStatus.SUCCESS
    assert "UniGuru Image Learning Feature Proposal" in doc.raw_text
    assert "Supports visual flashcards." in doc.raw_text


def test_2_docx_tables_and_headers_footers(tmp_path: Path) -> None:
    p = tmp_path / "structured.docx"
    p.write_bytes(
        _make_docx_bytes(
            paragraphs=["Main body section."],
            table_rows=[["Feature", "Status"], ["Image Quiz", "Planned"]],
            header_text="UniGuru Confidential Header",
            footer_text="Page Footer Notice",
        )
    )
    doc = DocumentExtractor.extract(p)
    assert doc.status == ExtractionStatus.SUCCESS
    assert "Main body section." in doc.raw_text
    assert "Image Quiz | Planned" in doc.raw_text
    assert "UniGuru Confidential Header" in doc.raw_text
    assert "Page Footer Notice" in doc.raw_text
    assert doc.raw_text.count("UniGuru Confidential Header") == 1


def test_3_docx_textbox_extraction(tmp_path: Path) -> None:
    p = tmp_path / "textbox.docx"
    p.write_bytes(_make_docx_bytes(textbox_text="Callout inside Word textbox"))
    doc = DocumentExtractor.extract(p)
    assert doc.status == ExtractionStatus.SUCCESS
    assert "Callout inside Word textbox" in doc.raw_text


def test_4_empty_and_image_only_docx_handling(tmp_path: Path) -> None:
    p = tmp_path / "UniGuru_Image_Learning_Feature_Proposal (1).docx"
    p.write_bytes(_make_docx_bytes(paragraphs=[], add_dummy_media=True))
    doc = DocumentExtractor.extract(p)
    assert doc.status == ExtractionStatus.EMPTY
    assert doc.raw_text == ""
    assert doc.metadata["embedded_images_count"] == 1
    assert any("OCR is not enabled" in w for w in doc.warnings)


def test_5_malformed_docx_handling(tmp_path: Path) -> None:
    p = tmp_path / "broken.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document><unclosed")
    doc = DocumentExtractor.extract(p)
    assert doc.status == ExtractionStatus.CORRUPTED


def test_6_frontend_aborts_send_on_upload_failure() -> None:
    src = (_PROJECT_ROOT / "frontend" / "src" / "components" / "ChatContainer.tsx").read_text(encoding="utf-8")
    assert "if (failedAttachments.length > 0)" in src
    abort_idx = src.index("if (failedAttachments.length > 0)")
    send_idx = src.rindex("const response = await sendChatRequest(")
    assert abort_idx < send_idx


def _setup_api_test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import backend.service.api as api_mod
    import backend.retrieval.document_rag_manager as drm_mod

    store = DocumentMetadataStore(sqlite_path=tmp_path / "docs.db")
    mgr = DocumentRAGManager(store=store)
    mgr._embedder = _StubEmbedder()

    monkeypatch.setattr(drm_mod, "_document_rag_manager", mgr)
    monkeypatch.setattr(drm_mod, "UPLOAD_DOCS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(api_mod, "_require_user_identity", lambda req: {"id": req.headers.get("X-Test-User", "user-a"), "email": "a@test.local", "name": "User A"})
    return api_mod, mgr, TestClient(api_mod.app)


def test_7_failed_upload_then_prompt_does_not_call_qwen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api_mod, mgr, client = _setup_api_test_env(tmp_path, monkeypatch)
    created = client.post("/chat/create", json={"guruId": "guru-test", "title": "Test"}, headers={"X-Test-User": "user-a"}).json()
    chat_id = created["chat"]["id"]

    empty_docx = _make_docx_bytes(paragraphs=[], add_dummy_media=True)
    up = client.post(
        "/chat/upload",
        data={"chatId": chat_id},
        files={"file": ("UniGuru_Image_Learning_Feature_Proposal (1).docx", empty_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"X-Test-User": "user-a"},
    )
    assert up.status_code == 400
    assert mgr.get_session_documents(chat_id) == []

    with mock.patch.object(api_mod.conversation_router, "route_query", side_effect=AssertionError("route_query should not be called")) as _rq:
        res = client.post(
            "/chat/new",
            json={
                "chatId": chat_id,
                "message": "Attached file(s): UniGuru_Image_Learning_Feature_Proposal (1).docx. Please review and help with this attachment.",
            },
            headers={"X-Test-User": "user-a"},
        )
    assert res.status_code == 200
    body = res.json()["aiResponse"]
    assert "could not be processed" in body["content"]
    assert body["metadata"]["source_type"] == "document_unavailable"
    assert _rq.call_count == 0


def test_8_failed_upload_after_valid_doc_does_not_use_earlier_doc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api_mod, mgr, client = _setup_api_test_env(tmp_path, monkeypatch)
    created = client.post("/chat/create", json={"guruId": "guru-test", "title": "MultiDoc"}, headers={"X-Test-User": "user-a"}).json()
    chat_id = created["chat"]["id"]

    valid_docx = _make_docx_bytes(paragraphs=["Alpha document discusses climate policy."])
    up1 = client.post(
        "/chat/upload",
        data={"chatId": chat_id},
        files={"file": ("alpha.docx", valid_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"X-Test-User": "user-a"},
    )
    assert up1.status_code == 200

    empty_docx = _make_docx_bytes(paragraphs=[])
    up2 = client.post(
        "/chat/upload",
        data={"chatId": chat_id},
        files={"file": ("beta_empty.docx", empty_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"X-Test-User": "user-a"},
    )
    assert up2.status_code == 400

    with mock.patch.object(api_mod.conversation_router, "route_query", side_effect=AssertionError("must not fall back to alpha.docx")):
        res = client.post(
            "/chat/new",
            json={"chatId": chat_id, "message": "Summarize this document"},
            headers={"X-Test-User": "user-a"},
        )
    assert res.status_code == 200
    assert "beta_empty.docx" in res.json()["aiResponse"]["content"]
    assert res.json()["aiResponse"]["metadata"]["source_type"] == "document_unavailable"


def test_9_valid_upload_and_general_ai_still_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api_mod, mgr, client = _setup_api_test_env(tmp_path, monkeypatch)
    created = client.post("/chat/create", json={"guruId": "guru-test", "title": "ValidFlow"}, headers={"X-Test-User": "user-a"}).json()
    chat_id = created["chat"]["id"]

    valid_docx = _make_docx_bytes(paragraphs=["UniGuru Image Learning Feature Proposal details visual quizzes."])
    up = client.post(
        "/chat/upload",
        data={"chatId": chat_id},
        files={"file": ("proposal.docx", valid_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"X-Test-User": "user-a"},
    )
    assert up.status_code == 200

    with mock.patch.object(
        api_mod.conversation_router,
        "route_query",
        return_value={"answer": "Visual quizzes are covered.", "source_type": "uploaded_document", "verification_status": "VERIFIED"},
    ) as rq_mock:
        res_doc = client.post("/chat/new", json={"chatId": chat_id, "message": "Summarize this document"}, headers={"X-Test-User": "user-a"})
        assert res_doc.status_code == 200
        assert res_doc.json()["aiResponse"]["content"] == "Visual quizzes are covered."
        assert rq_mock.call_count == 1
        assert rq_mock.call_args.kwargs["context"]["has_session_documents"] is True

        # General AI question in a clean chat still routes normally
        res_gen = client.post("/chat/new", json={"message": "What is 2 + 2?"}, headers={"X-Test-User": "user-a"})
        assert res_gen.status_code == 200
        assert rq_mock.call_count == 2


def test_10_session_and_user_isolation_preserved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, mgr, client = _setup_api_test_env(tmp_path, monkeypatch)
    created = client.post("/chat/create", json={"guruId": "guru-test", "title": "Private"}, headers={"X-Test-User": "user-a"}).json()
    chat_id = created["chat"]["id"]

    valid_docx = _make_docx_bytes(paragraphs=["Confidential proposal content for user A."])
    up = client.post(
        "/chat/upload",
        data={"chatId": chat_id},
        files={"file": ("secret.docx", valid_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers={"X-Test-User": "user-a"},
    )
    assert up.status_code == 200

    chunks_b, diag_b = mgr.retrieve_chunks_with_diagnostics("Confidential", session_id=chat_id, authenticated_user_id="user-b")
    assert chunks_b == []
    assert "Unauthorized" in (diag_b.get("error") or "")

    chunks_other_sess, _ = mgr.retrieve_chunks_with_diagnostics("Confidential", session_id="other-session", authenticated_user_id="user-a")
    assert chunks_other_sess == []
