from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import quote

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_CHARACTERS = 200_000
MAX_PDF_PAGES = 200
MAX_DOCX_MEMBERS = 2_000
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_DOCX_MEMBER_BYTES = 20 * 1024 * 1024

TEXT_EXTENSIONS: dict[str, str] = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".csv": "text/csv",
    ".tsv": "text/tab-separated-values",
    ".json": "application/json",
    ".log": "text/plain",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".html": "text/html",
    ".htm": "text/html",
    ".xml": "application/xml",
}
SUPPORTED_EXTENSIONS = tuple(sorted([*TEXT_EXTENSIONS, ".pdf", ".docx"]))


class KnowledgeExtractionError(ValueError):
    http_status = 422
    reason = "extraction_failed"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class KnowledgeUnsupportedFile(KnowledgeExtractionError):
    http_status = 415
    reason = "unsupported_file"


class KnowledgeUploadTooLarge(KnowledgeExtractionError):
    http_status = 413
    reason = "too_large"


class _VisibleTextParser(HTMLParser):
    _SKIP_TAGS = {"script", "style", "noscript", "template"}
    _BLOCK_TAGS = {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
        elif tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.parts.append(data)


@dataclass(frozen=True)
class ExtractedKnowledge:
    content: str
    mime_type: str
    extension: str
    extractor: str
    source_bytes: int
    pages: int | None = None

    @property
    def extracted_characters(self) -> int:
        return len(self.content)


def safe_upload_filename(filename: str | None) -> str:
    raw = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = "".join(
        character for character in raw if ord(character) >= 32 and character != "\x7f"
    )
    cleaned = cleaned.strip()
    if not cleaned:
        raise KnowledgeUnsupportedFile("上传文件缺少有效文件名")
    return cleaned[:240]


def title_from_upload(title: str | None, filename: str) -> str:
    if title is not None:
        stripped = title.strip()
        if not stripped:
            raise KnowledgeExtractionError("知识文档标题不能为空")
        if len(stripped) > 240:
            raise KnowledgeExtractionError("知识文档标题最长 240 个字符")
        return stripped
    stem = PurePosixPath(filename).stem.strip()
    return (stem or "未命名文档")[:240]


def source_uri_from_upload(filename: str) -> str:
    return "upload://" + quote(filename, safe="")


def _normalize_text(value: str) -> str:
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        character for character in text if character in {"\n", "\t"} or ord(character) >= 32
    )
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise KnowledgeExtractionError("文本文件编码无效，无法解码") from exc
    if b"\x00" in data:
        raise KnowledgeExtractionError("文件看起来是二进制格式，不能按文本文件解析")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("gb18030")
    except UnicodeDecodeError as exc:
        raise KnowledgeExtractionError("文本文件需使用 UTF-8、UTF-16 或 GB18030 编码") from exc


def _extract_html(data: bytes) -> str:
    parser = _VisibleTextParser()
    parser.feed(_decode_text(data))
    parser.close()
    return _normalize_text("".join(parser.parts))


def _extract_pdf(data: bytes) -> tuple[str, int]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is declared in pyproject
        raise KnowledgeExtractionError("PDF 解析组件不可用") from exc
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
    except Exception as exc:
        raise KnowledgeExtractionError("PDF 文件无法解析") from exc
    if reader.is_encrypted:
        raise KnowledgeExtractionError("暂不支持加密或需要口令的 PDF 文件")
    pages = len(reader.pages)
    if pages == 0:
        raise KnowledgeExtractionError("PDF 文件没有页面")
    if pages > MAX_PDF_PAGES:
        raise KnowledgeUploadTooLarge(f"PDF 页数超过上限 {MAX_PDF_PAGES} 页")
    parts: list[str] = []
    total = 0
    for page in reader.pages:
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:
            raise KnowledgeExtractionError("PDF 文本抽取失败") from exc
        total += len(page_text)
        if total > MAX_EXTRACTED_CHARACTERS:
            raise KnowledgeUploadTooLarge(f"PDF 抽取文本超过上限 {MAX_EXTRACTED_CHARACTERS} 个字符")
        if page_text.strip():
            parts.append(page_text)
    return _normalize_text("\n\n".join(parts)), pages


def _validate_docx_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > MAX_DOCX_MEMBERS:
                raise KnowledgeUploadTooLarge("DOCX 压缩包成员数量超过安全上限")
            total = 0
            for member in members:
                if member.is_dir():
                    continue
                if member.file_size > MAX_DOCX_MEMBER_BYTES:
                    raise KnowledgeUploadTooLarge("DOCX 内部文件超过安全上限")
                total += member.file_size
                if total > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise KnowledgeUploadTooLarge("DOCX 解压后体积超过安全上限")
    except KnowledgeUploadTooLarge:
        raise
    except (zipfile.BadZipFile, OSError) as exc:
        raise KnowledgeExtractionError("DOCX 文件无法解析") from exc


def _extract_docx(data: bytes) -> str:
    _validate_docx_archive(data)
    try:
        from docx import Document as DocxDocument
    except ImportError as exc:  # pragma: no cover - dependency is declared in pyproject
        raise KnowledgeExtractionError("DOCX 解析组件不可用") from exc
    try:
        document = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise KnowledgeExtractionError("DOCX 文件无法解析") from exc
    parts: list[str] = []
    total = 0
    try:
        blocks = list(document.iter_inner_content())
    except AttributeError:  # pragma: no cover - compatibility with older python-docx
        blocks = [*document.paragraphs, *document.tables]
    for block in blocks:
        if hasattr(block, "rows"):
            for row in block.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    text = " | ".join(cells)
                    total += len(text)
                    parts.append(text)
        else:
            text = block.text.strip()
            if text:
                total += len(text)
                parts.append(text)
        if total > MAX_EXTRACTED_CHARACTERS:
            raise KnowledgeUploadTooLarge(
                f"DOCX 抽取文本超过上限 {MAX_EXTRACTED_CHARACTERS} 个字符"
            )
    return _normalize_text("\n".join(parts))


def extract_knowledge_file(filename: str | None, data: bytes) -> ExtractedKnowledge:
    safe_name = safe_upload_filename(filename)
    extension = PurePosixPath(safe_name).suffix.casefold()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(SUPPORTED_EXTENSIONS)
        raise KnowledgeUnsupportedFile(f"不支持的文件类型；当前支持: {supported}")
    if len(data) > MAX_UPLOAD_BYTES:
        raise KnowledgeUploadTooLarge(f"上传文件超过上限 {MAX_UPLOAD_BYTES} 字节")
    if not data:
        raise KnowledgeExtractionError("上传文件为空")
    if extension == ".pdf":
        content, pages = _extract_pdf(data)
        extractor = "pypdf"
        mime_type = "application/pdf"
    elif extension == ".docx":
        content = _extract_docx(data)
        pages = None
        extractor = "python-docx"
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif extension in {".html", ".htm"}:
        content = _extract_html(data)
        pages = None
        extractor = "stdlib-html"
        mime_type = TEXT_EXTENSIONS[extension]
    else:
        content = _normalize_text(_decode_text(data))
        pages = None
        extractor = "text-decoder"
        mime_type = TEXT_EXTENSIONS[extension]
    if not content:
        raise KnowledgeExtractionError("文件中未抽取到可用文本")
    if len(content) > MAX_EXTRACTED_CHARACTERS:
        raise KnowledgeUploadTooLarge(f"抽取文本超过上限 {MAX_EXTRACTED_CHARACTERS} 个字符")
    return ExtractedKnowledge(
        content=content,
        mime_type=mime_type,
        extension=extension,
        extractor=extractor,
        source_bytes=len(data),
        pages=pages,
    )
