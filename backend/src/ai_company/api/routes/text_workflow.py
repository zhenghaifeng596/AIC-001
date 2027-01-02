"""A3 minimal text workflow API (one endpoint only)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException

from ai_company.api.deps import CurrentUser, SessionDep
from ai_company.api.routes.media import _get_workflow_run
from ai_company.schemas.media import MediaWorkflowRunRead
from ai_company.services.text_workflow import (
    TextWorkflowExecutionFailed,
    TextWorkflowStateError,
    execute_text_workflow,
)

router = APIRouter(prefix="/media", tags=["text-workflow"])


@router.post(
    "/workflow-runs/{run_id}/execute-text",
    response_model=MediaWorkflowRunRead,
    summary="执行 A3 WF-MEDIA-03 最小确定性文本工作流",
)
def execute_text_workflow_route(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRunRead:
    """Execute only WF-MEDIA-03; does not perform human approval or publishing."""

    # Same ownership helper and row-lock pattern as the existing media routes.
    run = _get_workflow_run(db, run_id, current_user, lock=True)
    try:
        return execute_text_workflow(db, run=run, actor_id=current_user.id)
    except TextWorkflowStateError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except TextWorkflowExecutionFailed as exc:
        # The service already committed the controlled failed/revision_required
        # state and the corresponding TaskLog rows. Do not report success.
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="A3 text workflow execution rolled back",
        ) from exc
