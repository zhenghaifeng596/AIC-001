from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, literal, select
from sqlalchemy.orm import Session

from ai_company.db.models import KnowledgeDoc, Task, User
from ai_company.services.knowledge import (
    _match_condition,
    _match_score,
    _readable_condition,
    _search_terms,
)


def _try_search_terms(query: str) -> list[str]:
    try:
        return _search_terms(query)
    except HTTPException:
        return []


def _parse_task_knowledge_request(input_data: object) -> tuple[str | None, list[UUID], int]:
    if not isinstance(input_data, dict):
        return None, [], 2
    raw_query = input_data.get("knowledge_query")
    query = raw_query.strip() if isinstance(raw_query, str) else None
    if query is not None and (not query or len(query) > 200):
        query = None
    raw_ids = input_data.get("knowledge_doc_ids")
    doc_ids: list[UUID] = []
    if isinstance(raw_ids, list):
        for raw_id in raw_ids[:10]:
            try:
                parsed = UUID(str(raw_id))
            except (ValueError, TypeError, AttributeError):
                continue
            if parsed not in doc_ids:
                doc_ids.append(parsed)
    raw_limit = input_data.get("knowledge_limit")
    requested_limit = 2
    if isinstance(raw_limit, int) and not isinstance(raw_limit, bool):
        requested_limit = max(1, min(raw_limit, 5))
    return query, doc_ids, requested_limit


def retrieve_task_knowledge(
    db: Session,
    task: Task,
    *,
    limit: int = 2,
) -> list[KnowledgeDoc]:
    """Resolve task-referenced knowledge using the task owner's permissions.

    The task owner, not the privileged caller who might trigger the run, is the
    authorization subject. Unauthorized explicit document IDs are silently
    excluded and never appear in prompt context or citations.
    """

    query, doc_ids, requested_limit = _parse_task_knowledge_request(task.input_data)
    if task.created_by_id is None or (query is None and not doc_ids):
        return []
    owner = db.get(User, task.created_by_id)
    if owner is None or not owner.is_active:
        return []
    effective_limit = max(1, min(requested_limit, limit))
    conditions: list[Any] = [KnowledgeDoc.is_archived.is_(False)]
    readable = _readable_condition(owner)
    if readable is not None:
        conditions.append(readable)

    documents: list[KnowledgeDoc] = []
    seen: set[UUID] = set()
    if doc_ids:
        rows = db.scalars(
            select(KnowledgeDoc).where(*conditions, KnowledgeDoc.id.in_(doc_ids))
        ).all()
        by_id = {row.id: row for row in rows}
        for doc_id in doc_ids:
            document = by_id.get(doc_id)
            if document is None or document.id in seen:
                continue
            documents.append(document)
            seen.add(document.id)
            if len(documents) >= effective_limit:
                break

    remaining = effective_limit - len(documents)
    if query is not None and remaining > 0:
        terms = _try_search_terms(query)
        if terms:
            query_conditions = [
                *conditions,
                and_(*(_match_condition(term) for term in terms)),
            ]
            score_expression = literal(0)
            for term in terms:
                score_expression = score_expression + _match_score(term)
            rows = db.scalars(
                select(KnowledgeDoc)
                .where(*query_conditions)
                .order_by(
                    score_expression.desc(),
                    KnowledgeDoc.updated_at.desc(),
                    KnowledgeDoc.id,
                )
                .limit(remaining + len(seen) + 2)
            ).all()
            for document in rows:
                if document.id in seen:
                    continue
                documents.append(document)
                seen.add(document.id)
                if len(documents) >= effective_limit:
                    break
    return documents


def knowledge_prompt_records(
    documents: list[KnowledgeDoc],
    *,
    max_content_characters: int = 1200,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for document in documents:
        content = document.content
        records.append(
            {
                "document_id": str(document.id),
                "title": document.title,
                "version": document.version,
                "checksum_sha256": document.checksum_sha256,
                "source_uri": document.source_uri,
                "excerpt": document.excerpt,
                "content_excerpt": content[:max_content_characters],
                "content_truncated": len(content) > max_content_characters,
            }
        )
    return records


def knowledge_citation_records(documents: list[KnowledgeDoc]) -> list[dict[str, Any]]:
    return [
        {
            "document_id": str(document.id),
            "title": document.title,
            "version": document.version,
            "checksum_sha256": document.checksum_sha256,
            "source_uri": document.source_uri,
        }
        for document in documents
    ]
