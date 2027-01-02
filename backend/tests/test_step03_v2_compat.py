from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import test_media_api as tm
from ai_company.config import Settings
from ai_company.db.models import MediaWorkflowRun, Task, TaskLog
from ai_company.main import create_app

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="需要隔离 PostgreSQL _test 库"),
]


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="media-api-test-jwt-secret-" + "m" * 40,
        access_token_expire_minutes=60,
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
    )


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def client(api_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(api_settings)) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    tm._truncate_all(api_engine)
    try:
        yield
    finally:
        tm._truncate_all(api_engine)


def _counts(engine: Engine) -> tuple[int, int, int]:
    with Session(engine) as db:
        return (
            db.scalar(select(func.count()).select_from(MediaWorkflowRun)),
            db.scalar(select(func.count()).select_from(Task)),
            db.scalar(select(func.count()).select_from(TaskLog)),
        )


def test_v2_inserts_task_id_on_workflow_run_insert_without_late_update(
    client: TestClient,
    api_engine: Engine,
) -> None:
    _, headers = tm._bootstrap(client)
    project = tm._create_project(client, headers)
    statements: list[str] = []
    captured_params: list[object] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:  # type: ignore[no-untyped-def]
        if "media_workflow_runs" in statement:
            statements.append(statement)
            captured_params.append(parameters)

    engine = client.app.state.engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        run = tm._create_run(client, headers, str(project["id"]), key="v2-insert-order")
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    inserts = [
        s for s in statements if re.search(r"\bINSERT\s+INTO\s+media_workflow_runs\b", s, re.I)
    ]
    updates = [s for s in statements if re.search(r"\bUPDATE\s+media_workflow_runs\b", s, re.I)]
    assert len(inserts) == 1, statements
    assert "task_id" in inserts[0], inserts[0]
    assert updates == [], updates
    assert run["task_id"]
    # The first INSERT must bind a real task_id, not NULL.
    insert_params = captured_params[statements.index(inserts[0])]
    assert isinstance(insert_params, dict), type(insert_params)
    assert insert_params.get("task_id") is not None
    assert str(insert_params["task_id"]) == str(run["task_id"])

    with Session(api_engine) as db:
        task = db.get(Task, UUID(str(run["task_id"])))
        assert task is not None and task.status.value == "pending"
        assert task.input_data["media_workflow_run_id"] == run["id"]
        assert _counts(api_engine) == (1, 1, 1)


def test_v2_idempotent_same_key_returns_existing_without_orphan_tasks(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = tm._bootstrap(client)
    project = tm._create_project(client, headers)
    first = tm._create_run(client, headers, str(project["id"]), key="v2-seq-idempotent")
    retry = client.post(
        f"{tm.API}/media/workflow-runs",
        headers=headers,
        json={
            "workflow_code": "WF-MEDIA-05",
            "project_id": project["id"],
            "idempotency_key": "v2-seq-idempotent",
            "max_retries": 1,
            "timeout_at": "2026-12-31T10:00:00+08:00",
        },
    )
    assert retry.status_code == 200, retry.text
    assert retry.json()["id"] == first["id"]
    assert _counts(api_engine) == (1, 1, 1)


def test_v2_concurrent_same_idempotency_has_one_run_and_one_task(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = tm._bootstrap(client)
    project = tm._create_project(client, headers)
    payload = {
        "workflow_code": "WF-MEDIA-05",
        "project_id": project["id"],
        "idempotency_key": "v2-concurrent-idempotent",
        "max_retries": 1,
        "timeout_at": "2026-12-31T10:00:00+08:00",
    }
    calls = [
        (f"v2-idem-{index}", "POST", f"{tm.API}/media/workflow-runs", headers, payload)
        for index in range(4)
    ]
    results = tm._parallel_api_calls(api_settings, calls)
    assert all(r["status"] in {200, 201, 409} for r in results), results
    assert sum(r["status"] == 201 for r in results) == 1
    success_ids = {str(r["body"]["id"]) for r in results if r["status"] in {200, 201}}
    assert len(success_ids) == 1
    assert _counts(api_engine) == (1, 1, 1)
    with Session(api_engine) as db:
        run_rows = [
            {"id": str(row.id), "task_id": str(row.task_id), "status": row.status}
            for row in db.scalars(select(MediaWorkflowRun).order_by(MediaWorkflowRun.id)).all()
        ]
        task_rows = [
            {"id": str(row.id), "status": row.status.value}
            for row in db.scalars(select(Task).order_by(Task.id)).all()
        ]
    print(
        "CONCURRENT_IDEMPOTENCY_RECORD="
        + json.dumps(
            {
                "requests": [
                    {
                        "label": row["label"],
                        "thread_id": row["thread_id"],
                        "http_status": row["status"],
                        "returned_workflow_run_id": (
                            row["body"].get("id") if isinstance(row["body"], dict) else None
                        ),
                        "response_detail": (
                            row["body"].get("detail") if isinstance(row["body"], dict) else None
                        ),
                    }
                    for row in results
                ],
                "final_counts": {
                    "runs": _counts(api_engine)[0],
                    "tasks": _counts(api_engine)[1],
                    "task_logs": _counts(api_engine)[2],
                },
                "db_runs": run_rows,
                "db_tasks": task_rows,
            },
            ensure_ascii=False,
            default=str,
        )
    )
    retry = client.post(f"{tm.API}/media/workflow-runs", headers=headers, json=payload)
    assert retry.status_code == 200
    assert retry.json()["id"] in success_ids
    assert _counts(api_engine) == (1, 1, 1)


def test_v2_create_failure_rolls_back_inserted_task(client: TestClient, api_engine: Engine) -> None:
    _, headers = tm._bootstrap(client)
    project = tm._create_project(client, headers)
    with api_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE OR REPLACE FUNCTION public.test_v2_fail_run_insert()
                RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                  IF NEW.idempotency_key = 'v2-force-run-failure' THEN
                    RAISE EXCEPTION 'forced run insert failure' USING ERRCODE = '23514';
                  END IF;
                  RETURN NEW;
                END $$;
                DROP TRIGGER IF EXISTS test_v2_fail_run_insert ON media_workflow_runs;
                CREATE TRIGGER test_v2_fail_run_insert
                  BEFORE INSERT ON media_workflow_runs
                  FOR EACH ROW EXECUTE FUNCTION public.test_v2_fail_run_insert();
                """
            )
        )
    try:
        response = client.post(
            f"{tm.API}/media/workflow-runs",
            headers=headers,
            json={
                "workflow_code": "WF-MEDIA-05",
                "project_id": project["id"],
                "idempotency_key": "v2-force-run-failure",
                "max_retries": 1,
                "timeout_at": "2026-12-31T10:00:00+08:00",
            },
        )
        assert response.status_code == 409, response.text
    finally:
        with api_engine.begin() as connection:
            connection.execute(
                text("DROP TRIGGER IF EXISTS test_v2_fail_run_insert ON media_workflow_runs")
            )
            connection.execute(text("DROP FUNCTION IF EXISTS public.test_v2_fail_run_insert()"))
    assert _counts(api_engine) == (0, 0, 0)
    print(
        "FAILURE_ROLLBACK_COUNTS="
        + json.dumps(dict(zip(("runs", "tasks", "task_logs"), _counts(api_engine))))
    )
