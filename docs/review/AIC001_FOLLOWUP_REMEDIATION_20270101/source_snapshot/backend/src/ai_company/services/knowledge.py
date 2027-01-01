from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import and_, case, func, literal, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_company.db.models import KnowledgeDoc, Project, User
from ai_company.schemas.knowledge import (
    KnowledgeDocCreate,
    KnowledgeDocListResponse,
    KnowledgeDocSummary,
    KnowledgeDocUpdate,
    KnowledgeSearchItem,
    KnowledgeSearchResponse,
)
from ai_company.services.knowledge_extraction import (
    KnowledgeExtractionError,
    extract_knowledge_file,
    safe_upload_filename,
    source_uri_from_upload,
    title_from_upload,
)

audit_logger = logging.getLogger("ai_company.audit.knowledge")
audit_logger.setLevel(logging.INFO)
if not any(getattr(handler, "_aic001_knowledge_audit", False) for handler in audit_logger.handlers):
    _audit_handler = logging.StreamHandler()
    _audit_handler.setFormatter(logging.Formatter("%(message)s"))
    _audit_handler._aic001_knowledge_audit = True
    audit_logger.addHandler(_audit_handler)
audit_logger.propagate = False

_LIKE_ESCAPE = "\\"


def _audit(
    action: str,
    outcome: str,
    user: User,
    *,
    doc_id: UUID | None = None,
    project_id: UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Emit a structured audit event without document bodies or search text."""

    event = {
        "schema": "aic001.knowledge.audit/1.0",
        "event_id": uuid.uuid4().hex,
        "event_time": datetime.now(UTC).isoformat(),
        "action": action,
        "outcome": outcome,
        "actor_user_id": str(user.id),
        "doc_id": str(doc_id) if doc_id is not None else None,
        "project_id": str(project_id) if project_id is not None else None,
        "details": details or {},
    }
    audit_logger.info(json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def _is_privileged(user: User) -> bool:
    return user.role in {"founder", "admin"}


def _checksum(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _derive_excerpt(content: str) -> str:
    return " ".join(content.split())[:240]


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _like_pattern(term: str) -> str:
    return f"%{_escape_like(term)}%"


def _search_terms(query: str) -> list[str]:
    terms = list(dict.fromkeys(term.lower() for term in query.split() if term))
    if not terms:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="检索词不能为空",
        )
    if len(terms) > 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="检索词最多包含 8 个词",
        )
    if any(len(term) > 64 for term in terms):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="单个检索词最长 64 个字符",
        )
    return terms


def _match_condition(term: str) -> Any:
    pattern = _like_pattern(term)
    return or_(
        KnowledgeDoc.title.ilike(pattern, escape=_LIKE_ESCAPE),
        KnowledgeDoc.content.ilike(pattern, escape=_LIKE_ESCAPE),
        KnowledgeDoc.source_uri.ilike(pattern, escape=_LIKE_ESCAPE),
        KnowledgeDoc.excerpt.ilike(pattern, escape=_LIKE_ESCAPE),
    )


def _match_score(term: str) -> Any:
    pattern = _like_pattern(term)
    return (
        case((KnowledgeDoc.title.ilike(pattern, escape=_LIKE_ESCAPE), 3), else_=0)
        + case((KnowledgeDoc.content.ilike(pattern, escape=_LIKE_ESCAPE), 1), else_=0)
        + case(
            (KnowledgeDoc.source_uri.ilike(pattern, escape=_LIKE_ESCAPE), 1),
            else_=0,
        )
        + case(
            (KnowledgeDoc.excerpt.ilike(pattern, escape=_LIKE_ESCAPE), 1),
            else_=0,
        )
    )


def _match_excerpt(content: str, terms: list[str], fallback: str | None) -> str:
    collapsed = " ".join(content.split())
    lowered = collapsed.casefold()
    position = -1
    for term in terms:
        found = lowered.find(term.casefold())
        if found >= 0 and (position < 0 or found < position):
            position = found
    if position < 0:
        return (fallback or collapsed[:240])[:240]
    start = max(0, position - 80)
    end = min(len(collapsed), position + 160)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(collapsed) else ""
    return f"{prefix}{collapsed[start:end]}{suffix}"


def _readable_condition(user: User) -> Any | None:
    if _is_privileged(user):
        return None
    owned_projects = select(Project.id).where(Project.owner_id == user.id)
    return or_(
        KnowledgeDoc.project_id.is_(None),
        KnowledgeDoc.project_id.in_(owned_projects),
    )


def _get_project(
    db: Session,
    project_id: UUID,
    user: User,
    *,
    action: str,
    doc_id: UUID | None = None,
) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在",
        )
    if not _is_privileged(user) and project.owner_id != user.id:
        _audit(
            action,
            "denied",
            user,
            doc_id=doc_id,
            project_id=project_id,
            details={"reason": "project_access_denied"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该项目的知识文档",
        )
    return project


def _get_document(db: Session, doc_id: UUID) -> KnowledgeDoc:
    document = db.get(KnowledgeDoc, doc_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="知识文档不存在",
        )
    return document


def _project_for_document(db: Session, document: KnowledgeDoc) -> Project | None:
    if document.project_id is None:
        return None
    return db.get(Project, document.project_id)


def _can_manage(document: KnowledgeDoc, project: Project | None, user: User) -> bool:
    if _is_privileged(user):
        return True
    if document.project_id is None:
        return document.uploaded_by_id == user.id
    return project is not None and project.owner_id == user.id


def _ensure_can_manage(
    document: KnowledgeDoc,
    project: Project | None,
    user: User,
    *,
    action: str,
) -> None:
    if _can_manage(document, project, user):
        return
    reason = (
        "global_document_management_requires_privileged_user"
        if document.project_id is None
        else "project_access_denied"
    )
    _audit(
        action,
        "denied",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details={"reason": reason},
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="无权管理该知识文档",
    )


def _ensure_can_read(
    document: KnowledgeDoc,
    project: Project | None,
    user: User,
) -> None:
    if _is_privileged(user):
        return
    if document.project_id is not None:
        if project is None or project.owner_id != user.id:
            _audit(
                "read",
                "denied",
                user,
                doc_id=document.id,
                project_id=document.project_id,
                details={"reason": "project_access_denied"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问该知识文档",
            )
    if document.is_archived and not _can_manage(document, project, user):
        _audit(
            "read",
            "denied",
            user,
            doc_id=document.id,
            project_id=document.project_id,
            details={"reason": "archived_document_not_visible"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="知识文档不存在",
        )


def create_knowledge_doc(
    db: Session,
    user: User,
    payload: KnowledgeDocCreate,
) -> KnowledgeDoc:
    _ensure_create_allowed(db, user, payload.project_id, action="create")
    document = _new_document(
        user,
        payload,
    )
    document = _save_new_document(
        db,
        user,
        document,
        action="create",
        project_id=payload.project_id,
    )
    _audit(
        "create",
        "success",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details={
            "version": document.version,
            "content_length": len(document.content),
            "checksum_sha256": document.checksum_sha256,
            "tags_count": len(document.tags),
        },
    )
    return document


def _ensure_create_allowed(
    db: Session,
    user: User,
    project_id: UUID | None,
    *,
    action: str,
) -> None:
    if project_id is None:
        if not _is_privileged(user):
            _audit(
                action,
                "denied",
                user,
                details={"reason": "global_document_creation_requires_privileged_user"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="仅创始人或管理员可创建未归属项目的知识文档",
            )
        return
    _get_project(db, project_id, user, action=action)


def ensure_upload_allowed(
    db: Session,
    user: User,
    project_id: UUID | None,
) -> None:
    _ensure_create_allowed(db, user, project_id, action="upload")


def _new_document(user: User, payload: KnowledgeDocCreate) -> KnowledgeDoc:
    return KnowledgeDoc(
        project_id=payload.project_id,
        title=payload.title,
        content=payload.content,
        excerpt=payload.excerpt or _derive_excerpt(payload.content),
        source_uri=payload.source_uri,
        mime_type=payload.mime_type,
        checksum_sha256=_checksum(payload.content),
        tags=payload.tags,
        version=1,
        is_archived=False,
        uploaded_by_id=user.id,
    )


def _save_new_document(
    db: Session,
    user: User,
    document: KnowledgeDoc,
    *,
    action: str,
    project_id: UUID | None,
) -> KnowledgeDoc:
    db.add(document)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        _audit(
            action,
            "failure",
            user,
            project_id=project_id,
            details={"reason": "integrity_error"},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="知识文档数据违反数据库约束",
        ) from exc
    db.refresh(document)
    return document


def upload_knowledge_doc(
    db: Session,
    user: User,
    *,
    filename: str | None,
    data: bytes,
    project_id: UUID | None,
    title: str | None,
    tags: list[str] | None,
    source_uri: str | None,
) -> KnowledgeDoc:
    _ensure_create_allowed(db, user, project_id, action="upload")
    try:
        safe_name = safe_upload_filename(filename)
        extracted = extract_knowledge_file(safe_name, data)
        content_checksum = _checksum(extracted.content)
        payload = KnowledgeDocCreate(
            title=title_from_upload(title, safe_name),
            content=extracted.content,
            source_uri=(
                source_uri if source_uri is not None else source_uri_from_upload(content_checksum)
            ),
            mime_type=extracted.mime_type,
            tags=tags or [],
            project_id=project_id,
        )
    except KnowledgeExtractionError as exc:
        _audit(
            "upload",
            "failure",
            user,
            project_id=project_id,
            details={"reason": exc.reason, "file_bytes": len(data)},
        )
        raise HTTPException(status_code=exc.http_status, detail=exc.detail) from exc
    except ValidationError as exc:
        _audit(
            "upload",
            "failure",
            user,
            project_id=project_id,
            details={"reason": "validation_error", "file_bytes": len(data)},
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.errors(include_url=False, include_context=False, include_input=False),
        ) from exc

    document = _save_new_document(
        db,
        user,
        _new_document(user, payload),
        action="upload",
        project_id=project_id,
    )
    _audit(
        "upload",
        "success",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details={
            "version": document.version,
            "content_length": len(document.content),
            "checksum_sha256": document.checksum_sha256,
            "tags_count": len(document.tags),
            "source_bytes": extracted.source_bytes,
            "extracted_characters": extracted.extracted_characters,
            "extractor": extracted.extractor,
            "source_extension": extracted.extension,
            "pdf_pages": extracted.pages,
        },
    )
    return document


def list_knowledge_docs(
    db: Session,
    user: User,
    *,
    project_id: UUID | None,
    limit: int,
    offset: int,
) -> KnowledgeDocListResponse:
    conditions: list[Any] = [KnowledgeDoc.is_archived.is_(False)]
    if project_id is not None:
        _get_project(db, project_id, user, action="list")
        conditions.append(KnowledgeDoc.project_id == project_id)
    else:
        readable = _readable_condition(user)
        if readable is not None:
            conditions.append(readable)
    total = db.scalar(select(func.count()).select_from(KnowledgeDoc).where(*conditions)) or 0
    rows = db.scalars(
        select(KnowledgeDoc)
        .where(*conditions)
        .order_by(KnowledgeDoc.updated_at.desc(), KnowledgeDoc.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return KnowledgeDocListResponse(
        items=[KnowledgeDocSummary.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def read_knowledge_doc(db: Session, user: User, doc_id: UUID) -> KnowledgeDoc:
    document = _get_document(db, doc_id)
    project = _project_for_document(db, document)
    _ensure_can_read(document, project, user)
    _audit(
        "read",
        "success",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details={"version": document.version, "archived": document.is_archived},
    )
    return document


def update_knowledge_doc(
    db: Session,
    user: User,
    doc_id: UUID,
    payload: KnowledgeDocUpdate,
) -> KnowledgeDoc:
    document = _get_document(db, doc_id)
    project = _project_for_document(db, document)
    _ensure_can_manage(document, project, user, action="update")
    updates = payload.model_dump(exclude_unset=True)

    if "project_id" in updates:
        if not _is_privileged(user):
            _audit(
                "update",
                "denied",
                user,
                doc_id=document.id,
                project_id=document.project_id,
                details={"reason": "project_reassignment_requires_privileged_user"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="仅创始人或管理员可变更知识文档所属项目",
            )
        new_project_id = updates["project_id"]
        if new_project_id is not None:
            _get_project(db, new_project_id, user, action="update", doc_id=document.id)

    content_changed = False
    if "content" in updates:
        new_content = updates["content"]
        new_checksum = _checksum(new_content)
        if new_checksum != document.checksum_sha256:
            document.content = new_content
            document.checksum_sha256 = new_checksum
            document.version += 1
            content_changed = True
            if "excerpt" not in updates:
                document.excerpt = _derive_excerpt(new_content)

    if "excerpt" in updates:
        document.excerpt = updates["excerpt"] or _derive_excerpt(document.content)
    if "title" in updates:
        document.title = updates["title"]
    if "source_uri" in updates:
        document.source_uri = updates["source_uri"]
    if "mime_type" in updates:
        document.mime_type = updates["mime_type"]
    if "tags" in updates:
        document.tags = updates["tags"]
    if "project_id" in updates:
        document.project_id = updates["project_id"]

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        _audit(
            "update",
            "failure",
            user,
            doc_id=document.id,
            project_id=document.project_id,
            details={"reason": "integrity_error"},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="知识文档数据违反数据库约束",
        ) from exc
    db.refresh(document)
    audit_details: dict[str, Any] = {
        "changed_fields": sorted(updates),
        "version": document.version,
        "content_changed": content_changed,
    }
    if content_changed:
        audit_details.update(
            {
                "content_length": len(document.content),
                "checksum_sha256": document.checksum_sha256,
            }
        )
    _audit(
        "update",
        "success",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details=audit_details,
    )
    return document


def archive_knowledge_doc(db: Session, user: User, doc_id: UUID) -> None:
    document = _get_document(db, doc_id)
    project = _project_for_document(db, document)
    _ensure_can_manage(document, project, user, action="archive")
    already_archived = document.is_archived
    if not already_archived:
        document.is_archived = True
        db.commit()
    _audit(
        "archive",
        "success",
        user,
        doc_id=document.id,
        project_id=document.project_id,
        details={"version": document.version, "already_archived": already_archived},
    )


def search_knowledge_docs(
    db: Session,
    user: User,
    *,
    query: str,
    project_id: UUID | None,
    limit: int,
    offset: int,
) -> KnowledgeSearchResponse:
    terms = _search_terms(query)
    conditions: list[Any] = [KnowledgeDoc.is_archived.is_(False)]
    if project_id is not None:
        _get_project(db, project_id, user, action="search")
        conditions.append(KnowledgeDoc.project_id == project_id)
    else:
        readable = _readable_condition(user)
        if readable is not None:
            conditions.append(readable)
    conditions.append(and_(*(_match_condition(term) for term in terms)))

    score_expression = literal(0)
    for term in terms:
        score_expression = score_expression + _match_score(term)

    total = db.scalar(select(func.count()).select_from(KnowledgeDoc).where(*conditions)) or 0
    rows = db.execute(
        select(KnowledgeDoc, score_expression.label("score"))
        .where(*conditions)
        .order_by(
            score_expression.desc(),
            KnowledgeDoc.updated_at.desc(),
            KnowledgeDoc.id,
        )
        .limit(limit)
        .offset(offset)
    ).all()
    items: list[KnowledgeSearchItem] = []
    for document, score in rows:
        summary = KnowledgeDocSummary.model_validate(document)
        items.append(
            KnowledgeSearchItem(
                **summary.model_dump(),
                score=int(score),
                match_excerpt=_match_excerpt(document.content, terms, document.excerpt),
            )
        )
    _audit(
        "search",
        "success",
        user,
        project_id=project_id,
        details={
            "query_length": len(query),
            "term_count": len(terms),
            "result_count": total,
            "limit": limit,
            "offset": offset,
            "project_filter_present": project_id is not None,
        },
    )
    return KnowledgeSearchResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )
