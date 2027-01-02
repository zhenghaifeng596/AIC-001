from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from ai_company.schemas.knowledge_citations import ModelKnowledgeCitation
from ai_company.services.knowledge_model_citations import (
    ModelKnowledgeCitationsInvalid,
    validate_model_knowledge_citations,
)

QUOTE = "授权知识内容可作为初始假设来源"


def _context() -> list[dict[str, object]]:
    return [
        {
            "document_id": str(uuid4()),
            "title": "授权知识文档",
            "version": 2,
            "checksum_sha256": "a" * 64,
            "source_uri": "doc://authorized",
            "content_excerpt": f"AIC-KB-QUERY {QUOTE}，并包含第二段授权内容。",
        }
    ]


def test_no_knowledge_context_accepts_no_citations() -> None:
    assert validate_model_knowledge_citations([], None) == []
    assert validate_model_knowledge_citations([], []) == []


def test_no_knowledge_context_rejects_model_authored_citations() -> None:
    citation = ModelKnowledgeCitation(document_id=uuid4(), quote=QUOTE)
    with pytest.raises(ModelKnowledgeCitationsInvalid):
        validate_model_knowledge_citations([citation], None)


def test_supplied_context_requires_at_least_one_citation() -> None:
    with pytest.raises(ModelKnowledgeCitationsInvalid):
        validate_model_knowledge_citations([], _context())


def test_unknown_document_and_non_verbatim_quote_are_rejected() -> None:
    context = _context()
    unknown = ModelKnowledgeCitation(
        document_id=uuid4(),
        quote=str(context[0]["content_excerpt"]),
    )
    with pytest.raises(ModelKnowledgeCitationsInvalid):
        validate_model_knowledge_citations([unknown], context)

    wrong_quote = ModelKnowledgeCitation(
        document_id=context[0]["document_id"],  # type: ignore[arg-type]
        quote="这是模型改写后不在原文中的引用",
    )
    with pytest.raises(ModelKnowledgeCitationsInvalid):
        validate_model_knowledge_citations([wrong_quote], context)


def test_verbatim_quote_is_verified_and_deduplicated() -> None:
    context = _context()
    document_id = context[0]["document_id"]
    citation = ModelKnowledgeCitation(document_id=document_id, quote=QUOTE)  # type: ignore[arg-type]
    first = ModelKnowledgeCitation(document_id=document_id, quote=QUOTE)  # type: ignore[arg-type]
    verified = validate_model_knowledge_citations([citation, first], context)
    assert len(verified) == 1
    assert verified[0] == {
        "document_id": document_id,
        "title": "授权知识文档",
        "version": 2,
        "checksum_sha256": "a" * 64,
        "source_uri": "doc://authorized",
        "quote": QUOTE,
        "verified_against": "provided_content_excerpt",
    }


def test_schema_forbids_extra_fields_and_too_short_quotes() -> None:
    with pytest.raises(ValidationError):
        ModelKnowledgeCitation(document_id=uuid4(), quote="太短")
    with pytest.raises(ValidationError):
        ModelKnowledgeCitation(
            document_id=uuid4(),
            quote=QUOTE,
            source_uri="doc://forged",
        )  # type: ignore[call-arg]
