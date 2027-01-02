from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ai_company.api.deps import AdminUser, CurrentUser, SessionDep, SettingsDep
from ai_company.db.models import Agent, AgentTool, Task, ToolExecution, User
from ai_company.schemas.tools import (
    TOOL_NAMES,
    Decision,
    ToolCatalogItem,
    ToolCatalogResponse,
    ToolExecutionListResponse,
    ToolExecutionRead,
    ToolExecutionRequest,
    ToolGrantListResponse,
    ToolGrantRead,
    ToolGrantUpsertRequest,
)
from ai_company.services.tool_gateway import (
    TOOL_SPECS,
    ToolGateway,
    validate_grant_for_tool,
)
from ai_company.tooling import TechCenterToolkit
from ai_company.tooling.sandbox import build_sandbox_runner
from ai_company.tooling.workspace import WorkspaceViolation

router = APIRouter(prefix="/tools", tags=["tools"])


def _is_privileged(user: User) -> bool:
    return user.role in {"founder", "admin"}


def _require_toolkit(settings: SettingsDep) -> TechCenterToolkit:
    if not settings.tool_workspace_root:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="工具工作区未配置（TOOL_WORKSPACE_ROOT）",
        )
    try:
        return TechCenterToolkit(settings.tool_workspace_root)
    except (WorkspaceViolation, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="工具工作区不可用",
        ) from exc


@router.get("/catalog", response_model=ToolCatalogResponse)
def get_tool_catalog(current_user: CurrentUser) -> ToolCatalogResponse:
    del current_user
    return ToolCatalogResponse(
        tools=[
            ToolCatalogItem(
                name=spec.name,  # type: ignore[arg-type]
                description=spec.description,
                mutation=spec.mutation,
                branch_guarded=spec.branch_guarded,
            )
            for spec in TOOL_SPECS.values()
        ]
    )


@router.get("/grants", response_model=ToolGrantListResponse)
def list_tool_grants(
    db: SessionDep,
    admin: AdminUser,
    agent_id: UUID | None = None,
    tool_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ToolGrantListResponse:
    del admin
    conditions = []
    if agent_id is not None:
        conditions.append(AgentTool.agent_id == agent_id)
    if tool_name is not None:
        conditions.append(AgentTool.tool_name == tool_name)
    total = db.scalar(select(func.count()).select_from(AgentTool).where(*conditions)) or 0
    rows = db.scalars(
        select(AgentTool)
        .where(*conditions)
        .order_by(AgentTool.tool_name, AgentTool.agent_id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ToolGrantListResponse(
        items=[ToolGrantRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.put(
    "/grants/{agent_id}/{tool_name}",
    response_model=ToolGrantRead,
    status_code=status.HTTP_201_CREATED,
)
def upsert_tool_grant(
    agent_id: UUID,
    tool_name: str,
    payload: ToolGrantUpsertRequest,
    response: Response,
    db: SessionDep,
    admin: AdminUser,
) -> AgentTool:
    del admin
    if tool_name not in TOOL_NAMES:
        raise HTTPException(status_code=404, detail="工具不存在")
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    try:
        validate_grant_for_tool(tool_name, payload.permissions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    grant = db.scalar(
        select(AgentTool).where(AgentTool.agent_id == agent_id, AgentTool.tool_name == tool_name)
    )
    created = grant is None
    if grant is None:
        grant = AgentTool(agent_id=agent_id, tool_name=tool_name)
        db.add(grant)
    grant.description = payload.description
    grant.permissions = payload.permissions.model_dump(mode="json")
    grant.is_enabled = payload.is_enabled
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="工具授权违反数据库约束") from exc
    if not created:
        response.status_code = status.HTTP_200_OK
    return grant


@router.post("/execute", response_model=ToolExecutionRead)
def execute_tool(
    payload: ToolExecutionRequest,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> ToolExecution:
    task = db.scalar(select(Task).where(Task.id == payload.task_id).with_for_update())
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    toolkit = _require_toolkit(settings)
    agent = db.get(Agent, payload.agent_id)
    gateway = ToolGateway(db, toolkit, build_sandbox_runner(settings))
    try:
        execution = gateway.execute(
            user=current_user,
            task=task,
            agent=agent,
            tool_name=payload.tool_name,
            arguments=payload.arguments,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="工具执行审计写入失败") from exc
    if execution.permission_decision == "denied":
        raise HTTPException(
            status_code=403,
            detail={
                "code": execution.error_code,
                "message": execution.error_message,
                "execution_id": str(execution.id),
            },
        )
    return execution


@router.get("/executions", response_model=ToolExecutionListResponse)
def list_tool_executions(
    db: SessionDep,
    current_user: CurrentUser,
    task_id: UUID | None = None,
    agent_id: UUID | None = None,
    tool_name: str | None = None,
    decision: Decision | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ToolExecutionListResponse:
    conditions = []
    if not _is_privileged(current_user):
        conditions.append(ToolExecution.requested_by_user_id == current_user.id)
    if task_id is not None:
        conditions.append(ToolExecution.task_id == task_id)
    if agent_id is not None:
        conditions.append(ToolExecution.agent_id == agent_id)
    if tool_name is not None:
        conditions.append(ToolExecution.tool_name == tool_name)
    if decision is not None:
        conditions.append(ToolExecution.permission_decision == decision)
    total = db.scalar(select(func.count()).select_from(ToolExecution).where(*conditions)) or 0
    rows = db.scalars(
        select(ToolExecution)
        .where(*conditions)
        .order_by(ToolExecution.started_at.desc(), ToolExecution.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ToolExecutionListResponse(
        items=[ToolExecutionRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
