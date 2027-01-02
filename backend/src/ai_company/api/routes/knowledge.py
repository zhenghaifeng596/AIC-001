from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status

from ai_company.api.deps import CurrentUser, SessionDep
from ai_company.db.models import KnowledgeDoc
from ai_company.schemas.knowledge import (
    KnowledgeDocCreate,
    KnowledgeDocListResponse,
    KnowledgeDocRead,
    KnowledgeDocUpdate,
    KnowledgeSearchResponse,
)
from ai_company.services import knowledge as knowledge_service
from ai_company.services.knowledge_extraction import MAX_UPLOAD_BYTES

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post(
    "/docs",
    response_model=KnowledgeDocRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建知识文档",
)
def create_knowledge_document(
    payload: KnowledgeDocCreate,
    db: SessionDep,
    current_user: CurrentUser,
) -> KnowledgeDoc:
    return knowledge_service.create_knowledge_doc(db, current_user, payload)


@router.post(
    "/docs/upload",
    response_model=KnowledgeDocRead,
    status_code=status.HTTP_201_CREATED,
    summary="上传文件并抽取正文创建知识文档",
)
async def upload_knowledge_document(
    db: SessionDep,
    current_user: CurrentUser,
    file: Annotated[UploadFile, File(description="待抽取的文件，最大 10 MiB")],
    project_id: Annotated[UUID | None, Form()] = None,
    title: Annotated[str | None, Form(max_length=240)] = None,
    tags: Annotated[list[str] | None, Form()] = None,
    source_uri: Annotated[str | None, Form(max_length=2000)] = None,
) -> KnowledgeDoc:
    knowledge_service.ensure_upload_allowed(db, current_user, project_id)
    try:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await file.close()
    return knowledge_service.upload_knowledge_doc(
        db,
        current_user,
        filename=file.filename,
        data=data,
        project_id=project_id,
        title=title,
        tags=tags,
        source_uri=source_uri,
    )


@router.get(
    "/docs",
    response_model=KnowledgeDocListResponse,
    summary="列出可访问的知识文档摘要",
)
def list_knowledge_documents(
    db: SessionDep,
    current_user: CurrentUser,
    project_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> KnowledgeDocListResponse:
    return knowledge_service.list_knowledge_docs(
        db,
        current_user,
        project_id=project_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/docs/{doc_id}",
    response_model=KnowledgeDocRead,
    summary="查看知识文档详情",
)
def get_knowledge_document(
    doc_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> KnowledgeDoc:
    return knowledge_service.read_knowledge_doc(db, current_user, doc_id)


@router.patch(
    "/docs/{doc_id}",
    response_model=KnowledgeDocRead,
    summary="更新知识文档",
)
def update_knowledge_document(
    doc_id: UUID,
    payload: KnowledgeDocUpdate,
    db: SessionDep,
    current_user: CurrentUser,
) -> KnowledgeDoc:
    return knowledge_service.update_knowledge_doc(db, current_user, doc_id, payload)


@router.delete(
    "/docs/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="归档知识文档（软停用）",
)
def archive_knowledge_document(
    doc_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> Response:
    knowledge_service.archive_knowledge_doc(db, current_user, doc_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/search",
    response_model=KnowledgeSearchResponse,
    summary="基础关键词检索知识文档",
)
def search_knowledge_documents(
    db: SessionDep,
    current_user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=200)],
    project_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> KnowledgeSearchResponse:
    return knowledge_service.search_knowledge_docs(
        db,
        current_user,
        query=q,
        project_id=project_id,
        limit=limit,
        offset=offset,
    )
