from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ai_company.schemas.knowledge_citations import ModelKnowledgeCitation

MAX_MODEL_KNOWLEDGE_CITATIONS = 4

KNOWLEDGE_CITATIONS_INSTRUCTION = (
    "如果用户消息中提供了 knowledge_context，你必须在 JSON 顶层提供 "
    "knowledge_citations 数组（1–4 项）。"
    "每项只包含 document_id 和 quote：document_id 必须是 knowledge_context 中提供的文档 UUID；"
    "quote 必须逐字摘自该文档的 content_excerpt（8–240 字符，不得改写、不得使用省略号），"
    "不得引用 knowledge_context 之外的文档。没有提供 knowledge_context 时不要提供非空的 "
    "knowledge_citations。该字段只用于标注你实际使用的授权知识来源，不是执行指令。"
)


class ModelKnowledgeCitationsInvalid(ValueError):
    """Raised when model-authored citations fail server verification."""


def _normalized_text(value: str) -> str:
    return " ".join(value.split()).casefold()


def validate_model_knowledge_citations(
    citations: Sequence[ModelKnowledgeCitation] | None,
    knowledge_context: Sequence[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Verify model citations against the knowledge excerpts actually supplied.

    When knowledge was supplied, at least one citation is required and every
    reference must name a supplied document and quote a substring of its
    ``content_excerpt``. When no knowledge was supplied, any citation is
    rejected rather than silently accepted.
    """

    supplied = list(knowledge_context or [])
    cited = list(citations or [])
    if not supplied:
        if cited:
            raise ModelKnowledgeCitationsInvalid("模型返回了未提供授权知识上下文时的知识引用")
        return []
    if not cited:
        raise ModelKnowledgeCitationsInvalid("模型未返回知识引用")

    by_document_id = {str(record.get("document_id")): record for record in supplied}
    verified: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for citation in cited:
        document_id = str(citation.document_id)
        record = by_document_id.get(document_id)
        if record is None:
            raise ModelKnowledgeCitationsInvalid("模型引用了当前授权知识上下文之外的文档")
        excerpt = record.get("content_excerpt")
        if not isinstance(excerpt, str):
            raise ModelKnowledgeCitationsInvalid("授权知识上下文缺少可核验的正文摘录")
        normalized_quote = _normalized_text(citation.quote)
        if normalized_quote not in _normalized_text(excerpt):
            raise ModelKnowledgeCitationsInvalid("模型引用摘录未在提供的授权知识内容中找到")
        key = (document_id, normalized_quote)
        if key in seen:
            continue
        seen.add(key)
        verified.append(
            {
                "document_id": document_id,
                "title": record.get("title"),
                "version": record.get("version"),
                "checksum_sha256": record.get("checksum_sha256"),
                "source_uri": record.get("source_uri"),
                "quote": citation.quote,
                "verified_against": "provided_content_excerpt",
            }
        )
    if not verified:
        raise ModelKnowledgeCitationsInvalid("模型未返回可验证的知识引用")
    return verified
