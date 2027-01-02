from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ai_company.api.deps import AdminUser, CurrentUser, SessionDep
from ai_company.db.models import Agent, Department
from ai_company.schemas.agents import AgentCreate, AgentListResponse, AgentRead

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post(
    "",
    response_model=AgentRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建智能体（创始人/管理员）",
)
def create_agent(payload: AgentCreate, db: SessionDep, current_user: AdminUser) -> Agent:
    del current_user
    if payload.department_id is not None and db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="部门不存在")
    agent = Agent(**payload.model_dump())
    db.add(agent)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="智能体名称或 slug 已存在",
        ) from exc
    db.refresh(agent)
    return agent


@router.get("", response_model=AgentListResponse)
def list_agents(
    db: SessionDep,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AgentListResponse:
    del current_user
    total = db.scalar(select(func.count()).select_from(Agent)) or 0
    agents = db.scalars(
        select(Agent).order_by(Agent.created_at.asc(), Agent.id).limit(limit).offset(offset)
    ).all()
    return AgentListResponse(
        items=[AgentRead.model_validate(agent) for agent in agents],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{agent_id}", response_model=AgentRead)
def get_agent(agent_id: UUID, db: SessionDep, current_user: CurrentUser) -> Agent:
    del current_user
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="智能体不存在")
    return agent
