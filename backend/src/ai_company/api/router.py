from __future__ import annotations

from fastapi import APIRouter

from ai_company.api.routes import (
    agents,
    approvals,
    auth,
    health,
    knowledge,
    logs,
    manager,
    media,
    professional,
    tasks,
    text_workflow,
    tools,
    users,
)

api_router = APIRouter()
api_router.include_router(approvals.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(agents.router)
api_router.include_router(tasks.router)
api_router.include_router(logs.router)
api_router.include_router(manager.router)
api_router.include_router(professional.router)
api_router.include_router(media.router)
api_router.include_router(text_workflow.router)
api_router.include_router(tools.router)
api_router.include_router(health.router)
api_router.include_router(knowledge.router)
