from __future__ import annotations

import io

import pytest
from docx import Document

from ai_company.services import knowledge_extraction as extraction
from ai_company.services.knowledge_extraction import (
    KnowledgeExtractionError,
    KnowledgeUnsupportedFile,
    KnowledgeUploadTooLarge,
    extract_knowledge_file,
    safe_upload_filename,
    source_uri_from_upload,
    title_from_upload,
)


def _build_pdf(text: str) -> bytes:
    content = f"BT /F1 12 Tf 72 72 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(output)


def _build_docx() -> bytes:
    document = Document()
    document.add_heading("AIC-DOCX 标题", level=1)
    document.add_paragraph("AIC-DOCX-PARAGRAPH-20270101 正文")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "列一"
    table.cell(0, 1).text = "列二"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_extract_text_utf8_and_gb18030() -> None:
    utf8 = extract_knowledge_file("plain.txt", "AIC-UTF8 文本 ✅".encode())
    assert utf8.mime_type == "text/plain"
    assert utf8.extractor == "text-decoder"
    assert utf8.content == "AIC-UTF8 文本 ✅"
    gb = extract_knowledge_file("gb.txt", "AIC-GB18030 中文".encode("gb18030"))
    assert gb.content == "AIC-GB18030 中文"


def test_extract_html_skips_script_and_style() -> None:
    html = (
        "<html><head><style>BAD-STYLE</style></head><body>"
        "<script>BAD-SCRIPT</script><h1>AIC-HTML 标题</h1>"
        "<p>正文 &amp; 内容</p></body></html>"
    ).encode()
    extracted = extract_knowledge_file("page.html", html)
    assert extracted.mime_type == "text/html"
    assert "AIC-HTML 标题" in extracted.content
    assert "正文 & 内容" in extracted.content
    assert "BAD-SCRIPT" not in extracted.content
    assert "BAD-STYLE" not in extracted.content


def test_extract_docx_paragraphs_and_tables() -> None:
    extracted = extract_knowledge_file("sample.docx", _build_docx())
    assert extracted.extractor == "python-docx"
    assert extracted.mime_type.endswith("wordprocessingml.document")
    assert "AIC-DOCX 标题" in extracted.content
    assert "AIC-DOCX-PARAGRAPH-20270101 正文" in extracted.content
    assert "列一 | 列二" in extracted.content


def test_extract_pdf_text_and_page_count() -> None:
    extracted = extract_knowledge_file(
        "sample.pdf",
        _build_pdf("AIC-KB-PDF-MARKER-20270101"),
    )
    assert extracted.mime_type == "application/pdf"
    assert extracted.extractor == "pypdf"
    assert extracted.pages == 1
    assert "AIC-KB-PDF-MARKER-20270101" in extracted.content


def test_rejects_unsupported_empty_binary_and_invalid_docx_files() -> None:
    with pytest.raises(KnowledgeUnsupportedFile):
        extract_knowledge_file("malware.exe", b"MZ")
    with pytest.raises(KnowledgeExtractionError):
        extract_knowledge_file("empty.txt", b"")
    with pytest.raises(KnowledgeExtractionError):
        extract_knowledge_file("binary.txt", b"\x00\x01\x02")
    with pytest.raises(KnowledgeExtractionError):
        extract_knowledge_file("broken.docx", b"not-a-zip")


def test_upload_limits_are_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(extraction, "MAX_UPLOAD_BYTES", 8)
    with pytest.raises(KnowledgeUploadTooLarge):
        extract_knowledge_file("large.txt", b"123456789")
    monkeypatch.setattr(extraction, "MAX_UPLOAD_BYTES", 10 * 1024 * 1024)
    monkeypatch.setattr(extraction, "MAX_EXTRACTED_CHARACTERS", 5)
    with pytest.raises(KnowledgeUploadTooLarge):
        extract_knowledge_file("long.txt", b"123456")


def test_docx_archive_safety_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extraction, "MAX_DOCX_UNCOMPRESSED_BYTES", 1)
    with pytest.raises(KnowledgeUploadTooLarge):
        extract_knowledge_file("sample.docx", _build_docx())


def test_filename_title_and_source_uri_helpers() -> None:
    assert safe_upload_filename(r"C:\fakepath\市场资料.txt") == "市场资料.txt"
    assert title_from_upload(None, "市场资料.txt") == "市场资料"
    assert title_from_upload("自定义标题", "市场资料.txt") == "自定义标题"
    checksum = "a" * 64
    assert source_uri_from_upload(checksum) == f"upload://sha256/{checksum}"
    with pytest.raises(KnowledgeExtractionError):
        title_from_upload("   ", "市场资料.txt")
