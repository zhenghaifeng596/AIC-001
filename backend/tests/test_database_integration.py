from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, delete, func, insert, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_company.db.enums import MediaVersionStatus, TaskStatus
from ai_company.db.models import (
    Agent,
    AgentTool,
    Approval,
    Department,
    ErrorRecord,
    KnowledgeDoc,
    MediaApproval,
    MediaAsset,
    MediaBrandProfile,
    MediaBudgetPolicy,
    MediaBudgetReservation,
    MediaCostEntry,
    MediaGenerationJob,
    MediaProject,
    MediaPublication,
    MediaPublicationMetric,
    MediaPublishTarget,
    MediaReview,
    MediaRight,
    MediaTemplate,
    MediaVersion,
    MediaVersionAsset,
    MediaWorkflowRun,
    ModelUsage,
    Output,
    Performance,
    Project,
    SystemSetting,
    Task,
    TaskLog,
    ToolExecution,
    User,
    Workflow,
)

pytestmark = pytest.mark.integration

EXPECTED_TABLES = {
    "users",
    "departments",
    "agents",
    "agent_tools",
    "tasks",
    "task_logs",
    "workflows",
    "knowledge_docs",
    "projects",
    "approvals",
    "outputs",
    "performance",
    "errors",
    "model_usage",
    "system_settings",
}

EXPECTED_V3_TABLES = {
    "media_projects",
    "media_versions",
    "media_assets",
    "media_generation_jobs",
    "media_templates",
    "media_brand_profiles",
    "media_rights",
    "media_reviews",
    "media_approvals",
    "media_publications",
    "media_version_assets",
    "media_cost_entries",
    "media_budget_policies",
    "media_budget_reservations",
    "media_publish_targets",
    "media_workflow_runs",
    "media_publication_metrics",
    "tool_executions",
}

EXPECTED_A4_TABLES = {
    "auth_login_throttles",
    "model_budget_days",
    "model_budget_reservations",
    "model_budget_adjustments",
}

EXPECTED_TABLES |= EXPECTED_V3_TABLES | EXPECTED_A4_TABLES


def _test_database_url() -> str:
    value = os.environ.get("AI_COMPANY_TEST_DATABASE_URL")
    if not value:
        pytest.skip("需要已迁移的隔离 PostgreSQL 测试库")
    parsed = make_url(value)
    if parsed.drivername not in {"postgresql+psycopg", "postgresql"}:
        pytest.fail("测试必须使用 PostgreSQL")
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.fail("为避免误写生产库，测试数据库名必须以 _test 结尾")
    return value


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    selected = create_engine(_test_database_url(), pool_pre_ping=True)
    try:
        with selected.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
        yield selected
    finally:
        selected.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with engine.connect() as connection:
        outer_transaction = connection.begin()
        session = Session(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            session.close()
            outer_transaction.rollback()


def test_migrations_have_created_all_domain_tables_and_enums(engine: Engine) -> None:
    actual = set(inspect(engine).get_table_names())
    assert actual == EXPECTED_TABLES | {"alembic_version"}
    with engine.connect() as connection:
        current = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        status_values = (
            connection.execute(
                text(
                    "SELECT enumlabel FROM pg_enum "
                    "JOIN pg_type ON pg_type.oid = pg_enum.enumtypid "
                    "WHERE pg_type.typname = 'task_status' ORDER BY enumsortorder"
                )
            )
            .scalars()
            .all()
        )
        media_status_values = (
            connection.execute(
                text(
                    "SELECT enumlabel FROM pg_enum "
                    "JOIN pg_type ON pg_type.oid = pg_enum.enumtypid "
                    "WHERE pg_type.typname = 'media_version_status' ORDER BY enumsortorder"
                )
            )
            .scalars()
            .all()
        )
    assert current == "20261229_0003"
    assert tuple(status_values) == tuple(status.value for status in TaskStatus)
    assert tuple(media_status_values) == tuple(status.value for status in MediaVersionStatus)


def test_data_access_roundtrip_across_all_domains(db: Session) -> None:
    department = Department(name="市场研究部", code="research")
    db.add(department)
    db.flush()
    assert isinstance(department.id, uuid.UUID)
    assert department.created_at is not None
    assert department.updated_at is not None

    founder = User(
        email="founder@example.test",
        display_name="创始人",
        role="founder",
        department_id=department.id,
    )
    db.add(founder)
    db.flush()

    agent = Agent(
        name="市场调研智能体",
        slug="market-research",
        agent_type="specialist",
        department_id=department.id,
        model_provider="deepseek",
        model_name="deepseek-flash",
        max_calls_per_task=10,
    )
    db.add(agent)
    db.flush()
    db.add(
        AgentTool(
            agent_id=agent.id,
            tool_name="knowledge.search",
            permissions={"scope": "read_only"},
        )
    )

    project = Project(name="AI 办公市场研究", owner_id=founder.id)
    workflow = Workflow(code="WF01", name="任务接收", definition={"steps": []})
    knowledge = KnowledgeDoc(
        project_id=project.id if project.id else None,
        title="AI 办公市场资料",
        content="可检索的示例内容",
        checksum_sha256="a" * 64,
        tags=["市场", "AI"],
        uploaded_by_id=founder.id,
    )
    db.add_all([project, workflow])
    db.flush()
    knowledge.project_id = project.id
    db.add(knowledge)

    task = Task(
        task_number="TASK-20261223-0001",
        title="调研 AI 办公市场",
        description="整理市场规模与竞争对手",
        priority=2,
        project_id=project.id,
        created_by_id=founder.id,
        department_id=department.id,
        assigned_agent_id=agent.id,
        workflow_id=workflow.id,
        input_data={"topic": "market sizing", "region": "CN"},
        max_retries=2,
        max_model_calls=10,
        cost_limit_usd=Decimal("0.500000"),
        deadline_at=datetime(2026, 12, 31, 10, 0, tzinfo=UTC),
    )
    db.add(task)
    db.flush()

    assert isinstance(task.id, uuid.UUID)
    assert task.status is TaskStatus.pending
    assert task.retry_count == 0
    assert task.model_call_count == 0

    old_updated_at = task.updated_at
    task.status = TaskStatus.running
    task.started_at = datetime.now(UTC)
    db.flush()
    db.refresh(task)
    assert task.status is TaskStatus.running
    assert task.updated_at > old_updated_at

    log = TaskLog(
        task_id=task.id,
        agent_id=agent.id,
        event_type="task.started",
        message="开始执行任务",
        from_status=TaskStatus.pending,
        to_status=TaskStatus.running,
        details={"step": "market_research"},
        duration_ms=120,
    )
    approval = Approval(
        task_id=task.id,
        operation_type="external_publish",
        summary="拟对外发布调研报告",
        requested_by_id=founder.id,
        payload={"channel": "test"},
    )
    db.add_all([log, approval])
    db.flush()

    output = Output(
        task_id=task.id,
        agent_id=agent.id,
        approval_id=approval.id,
        title="市场调研报告",
        content="# 调研结果",
        checksum_sha256="b" * 64,
    )
    performance = Performance(
        agent_id=agent.id,
        task_id=task.id,
        metric_name="quality_score",
        metric_value=Decimal("0.9500"),
        notes="阶段 2 数据访问测试",
    )
    error = ErrorRecord(
        task_id=task.id,
        agent_id=agent.id,
        workflow_id=workflow.id,
        error_type="transient_timeout",
        message="模拟异常记录",
        retry_count=1,
        is_resolved=True,
        resolution="第二次尝试成功",
    )
    usage = ModelUsage(
        task_id=task.id,
        agent_id=agent.id,
        provider="deepseek",
        model_name="deepseek-flash",
        request_id="test-request",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        input_cost_usd=Decimal("0.000100"),
        output_cost_usd=Decimal("0.000050"),
        total_cost_usd=Decimal("0.000150"),
        latency_ms=420,
    )
    setting = SystemSetting(
        key="model.max_calls_per_task",
        value={"value": 10},
        category="cost_control",
        updated_by_id=founder.id,
    )
    db.add_all([output, performance, error, usage, setting])
    db.flush()

    assert db.scalar(select(Task).where(Task.status == TaskStatus.running)) is task
    assert db.scalar(select(Task).where(Task.input_data["topic"].astext == "market sizing")) is task
    assert db.scalar(select(TaskLog).where(TaskLog.task_id == task.id)) is log
    assert db.scalar(select(Approval).where(Approval.task_id == task.id)) is approval
    assert db.scalar(select(Output).where(Output.task_id == task.id)) is output
    assert db.scalar(select(Performance).where(Performance.task_id == task.id)) is performance
    assert db.scalar(select(ErrorRecord).where(ErrorRecord.task_id == task.id)) is error
    assert db.scalar(select(ModelUsage).where(ModelUsage.task_id == task.id)) is usage
    assert db.scalar(select(SystemSetting).where(SystemSetting.key == setting.key)) is setting
    assert db.scalar(select(func.count()).select_from(AgentTool)) == 1
    assert db.scalar(select(func.count()).select_from(KnowledgeDoc)) == 1

    all_ids = [
        department.id,
        founder.id,
        agent.id,
        project.id,
        workflow.id,
        knowledge.id,
        task.id,
        approval.id,
        output.id,
        performance.id,
        error.id,
        usage.id,
        setting.id,
    ]
    assert len(all_ids) == len(set(all_ids))


def test_task_delete_cascades_outputs_logs_and_approvals(db: Session) -> None:
    task = Task(task_number="TASK-20261223-0002", title="级联删除测试")
    db.add(task)
    db.flush()
    db.add_all(
        [
            TaskLog(task_id=task.id, event_type="created", message="已创建"),
            Approval(task_id=task.id, operation_type="delete", summary="审批删除"),
            Output(task_id=task.id, title="临时输出", content="内容"),
        ]
    )
    db.flush()

    db.execute(delete(Task).where(Task.id == task.id))
    db.flush()

    assert db.scalar(select(func.count()).select_from(TaskLog)) == 0
    assert db.scalar(select(func.count()).select_from(Approval)) == 0
    assert db.scalar(select(func.count()).select_from(Output)) == 0


def test_task_number_uniqueness_and_output_content_constraint(db: Session) -> None:
    task = Task(task_number="TASK-20261223-0003", title="第一个任务")
    db.add(task)
    db.flush()

    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(insert(Task).values(task_number="TASK-20261223-0003", title="重复编号"))

    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(insert(Output).values(task_id=task.id, title="无内容"))


def _create_v3_media_graph(db: Session) -> dict[str, object]:
    department = Department(name="V3 媒体测试部", code="v3-media-test")
    founder = User(
        email="v3-media@example.test",
        display_name="V3 媒体审批人",
        role="founder",
        department_id=department.id if department.id else None,
    )
    db.add_all([department, founder])
    db.flush()
    founder.department_id = department.id
    agent = Agent(
        name="V3 媒体测试智能体",
        slug="v3-media-test-agent",
        agent_type="specialist",
        department_id=department.id,
    )
    task = Task(task_number="TASK-20261223-0101", title="V3 媒体数据库测试任务")
    db.add_all([agent, task])
    db.flush()

    project = MediaProject(
        project_number="MEDIA-20261223-0001",
        title="V3 数据库模型测试项目",
        brief="仅用于隔离数据库模型测试",
        source_task_id=task.id,
        owner_id=founder.id,
        created_by_id=founder.id,
    )
    db.add(project)
    db.flush()
    manifest_hash = "a" * 64
    version = MediaVersion(
        project_id=project.id,
        version_no=1,
        status=MediaVersionStatus.approved,
        manifest={"schema_version": 1, "copy": "test"},
        manifest_sha256=manifest_hash,
        is_current=True,
        created_by_id=founder.id,
    )
    db.add(version)
    db.flush()

    job = MediaGenerationJob(
        project_id=project.id,
        version_id=version.id,
        task_id=task.id,
        agent_id=agent.id,
        kind="image_generate",
        idempotency_key="v3-job-idempotency-1",
        status="succeeded",
        request={"prompt": "database fixture only"},
        cost_category="image_generation",
        estimated_cost_usd=Decimal("0.010000"),
        actual_cost_usd=Decimal("0.008000"),
    )
    db.add(job)
    db.flush()
    asset = MediaAsset(
        project_id=project.id,
        source_job_id=job.id,
        kind="image",
        object_bucket="ai-company-test",
        object_key="media/test/project/version-1/image-1.png",
        file_name="image-1.png",
        mime_type="image/png",
        size_bytes=1024,
        width=1024,
        height=1024,
        checksum_sha256="b" * 64,
        created_by_agent_id=agent.id,
        provider="mock",
        provider_asset_id="asset-mock-1",
    )
    db.add(asset)
    db.flush()
    db.add(MediaVersionAsset(version_id=version.id, asset_id=asset.id, role="image"))
    template = MediaTemplate(
        code="v3-test-square-image",
        name="V3 测试方图模板",
        kind="square_image",
        aspect_ratio="1:1",
        width=1024,
        height=1024,
    )
    brand = MediaBrandProfile(code="v3-test-brand", name="V3 测试品牌", logo_asset_id=asset.id)
    right = MediaRight(
        asset_id=asset.id,
        rights_type="self_owned",
        status="cleared",
        allowed_uses={"social": True},
    )
    review = MediaReview(
        project_id=project.id,
        version_id=version.id,
        review_no=1,
        reviewer_agent_id=agent.id,
        verdict="pass",
        overall_score=90,
        checks={"image_decodable": True},
        reviewed_manifest_sha256=manifest_hash,
    )
    target = MediaPublishTarget(platform="mock_platform", account_label="test account")
    db.add_all([template, brand, right, review, target])
    db.flush()
    approval = MediaApproval(
        project_id=project.id,
        version_id=version.id,
        review_id=review.id,
        manifest_sha256=manifest_hash,
        status="approved",
        requested_by_id=founder.id,
        approver_id=founder.id,
        decided_at=datetime.now(UTC),
        decision_note="模型测试批准",
    )
    db.add(approval)
    db.flush()
    publication = MediaPublication(
        project_id=project.id,
        version_id=version.id,
        approval_id=approval.id,
        target_id=target.id,
        platform="mock_platform",
        idempotency_key="v3-publication-idempotency-1",
        content_manifest_sha256=manifest_hash,
        status="published",
        external_publication_id="mock-external-1",
        external_url="https://example.invalid/mock-post-1",
    )
    db.add(publication)
    db.flush()
    db.add(MediaPublicationMetric(publication_id=publication.id, metrics={"views": 123}))
    cost = MediaCostEntry(
        category="image_generation",
        provider="mock",
        project_id=project.id,
        version_id=version.id,
        task_id=task.id,
        job_id=job.id,
        amount=Decimal("0.010000"),
        amount_usd=Decimal("0.010000"),
        quantity=Decimal("1"),
        unit="image",
        price_version="mock-price-v1",
    )
    policy = MediaBudgetPolicy(
        scope="task",
        scope_ref=str(task.id),
        limit_usd=Decimal("1.000000"),
        generation_count_limit=10,
    )
    db.add_all([cost, policy])
    db.flush()
    reservation = MediaBudgetReservation(
        policy_id=policy.id,
        job_id=job.id,
        reserved_usd=Decimal("0.020000"),
        state="held",
    )
    run = MediaWorkflowRun(
        workflow_code="WF-MEDIA-05",
        project_id=project.id,
        version_id=version.id,
        task_id=task.id,
        idempotency_key="v3-workflow-idempotency-1",
    )
    tool = ToolExecution(
        task_id=task.id,
        agent_id=agent.id,
        requested_by_user_id=founder.id,
        tool_name="run_tests",
        action="pytest",
        permission_decision="allowed",
        arguments_summary={"args": ["-q"]},
        success=True,
        exit_code=0,
        duration_ms=10,
    )
    db.add_all([reservation, run, tool])
    db.flush()
    return {
        "department": department,
        "founder": founder,
        "agent": agent,
        "task": task,
        "project": project,
        "version": version,
        "job": job,
        "asset": asset,
        "template": template,
        "brand": brand,
        "right": right,
        "review": review,
        "target": target,
        "approval": approval,
        "publication": publication,
        "cost": cost,
        "policy": policy,
        "reservation": reservation,
        "run": run,
        "tool": tool,
        "manifest_hash": manifest_hash,
    }


def test_v3_media_graph_roundtrip_and_server_defaults(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    project = graph["project"]
    version = graph["version"]
    assert isinstance(project, MediaProject)
    assert project.project_number == "MEDIA-20261223-0001"
    assert project.target_platforms == []
    assert isinstance(version, MediaVersion)
    assert version.status is MediaVersionStatus.approved
    assert version.manifest_sha256 == graph["manifest_hash"]
    for name in ("job", "asset", "template", "brand", "right", "review", "target"):
        assert graph[name] is not None
    approval = graph["approval"]
    assert isinstance(approval, MediaApproval)
    assert approval.status == "approved"
    publication = graph["publication"]
    assert isinstance(publication, MediaPublication)
    assert publication.status == "published"
    assert isinstance(graph["reservation"], MediaBudgetReservation)
    assert isinstance(graph["run"], MediaWorkflowRun)
    assert isinstance(graph["tool"], ToolExecution)


def test_v3_one_current_version_per_project(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    version = graph["version"]
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaVersion(
                    project_id=version.project_id,
                    version_no=2,
                    status=MediaVersionStatus.draft,
                    manifest={"version": 2},
                    manifest_sha256="c" * 64,
                    is_current=True,
                )
            )
            db.flush()
    non_current = MediaVersion(
        project_id=version.project_id,
        version_no=2,
        status=MediaVersionStatus.draft,
        manifest={"version": 2},
        manifest_sha256="c" * 64,
        is_current=False,
    )
    db.add(non_current)
    db.flush()
    assert non_current.id is not None


def test_v3_approval_uniqueness_and_decision_constraints(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    version = graph["version"]
    founder = graph["founder"]
    pending = MediaApproval(
        project_id=version.project_id,
        version_id=version.id,
        manifest_sha256=graph["manifest_hash"],
        status="pending",
        requested_by_id=founder.id,
    )
    db.add(pending)
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaApproval(
                    project_id=version.project_id,
                    version_id=version.id,
                    manifest_sha256=graph["manifest_hash"],
                    status="pending",
                    requested_by_id=founder.id,
                )
            )
            db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaApproval(
                    project_id=version.project_id,
                    version_id=version.id,
                    manifest_sha256=graph["manifest_hash"],
                    status="approved",
                    approver_id=founder.id,
                    decided_at=datetime.now(UTC),
                )
            )
            db.flush()

    version2 = MediaVersion(
        project_id=version.project_id,
        version_no=2,
        status=MediaVersionStatus.awaiting_approval,
        manifest={"version": 2},
        manifest_sha256="c" * 64,
        is_current=False,
    )
    db.add(version2)
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaApproval(
                    project_id=version.project_id,
                    version_id=version2.id,
                    manifest_sha256="c" * 64,
                    status="approved",
                    requested_by_id=founder.id,
                )
            )
            db.flush()


def test_v3_publication_and_job_duplicate_guards(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    version = graph["version"]
    approval = graph["approval"]
    target = graph["target"]
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaPublication(
                    project_id=version.project_id,
                    version_id=version.id,
                    approval_id=approval.id,
                    target_id=target.id,
                    platform="mock_platform",
                    idempotency_key="v3-publication-duplicate-2",
                    content_manifest_sha256=graph["manifest_hash"],
                    status="publishing",
                )
            )
            db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaGenerationJob(
                    project_id=version.project_id,
                    kind="image_generate",
                    idempotency_key="v3-job-idempotency-1",
                    request={},
                )
            )
            db.flush()
    failed_attempt = MediaPublication(
        project_id=version.project_id,
        version_id=version.id,
        approval_id=approval.id,
        target_id=target.id,
        platform="mock_platform",
        idempotency_key="v3-publication-failed-3",
        content_manifest_sha256=graph["manifest_hash"],
        status="failed",
        error_code="mock_failed",
    )
    db.add(failed_attempt)
    db.flush()
    assert failed_attempt.id is not None


def test_v3_budget_reservation_requires_exactly_one_payment_reference(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    policy = MediaBudgetPolicy(
        scope="project",
        scope_ref="v3-second-policy",
        limit_usd=Decimal("1.000000"),
    )
    db.add(policy)
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaBudgetReservation(
                    policy_id=policy.id,
                    reserved_usd=Decimal("0.010000"),
                    state="held",
                )
            )
            db.flush()
    db.add(
        MediaBudgetReservation(
            policy_id=policy.id,
            job_id=graph["job"].id,
            reserved_usd=Decimal("0.010000"),
            state="held",
        )
    )
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaBudgetReservation(
                    policy_id=policy.id,
                    job_id=graph["job"].id,
                    publication_id=graph["publication"].id,
                    reserved_usd=Decimal("0.010000"),
                    state="held",
                )
            )
            db.flush()


def test_v3_workflow_code_and_tool_execution_constraints(db: Session) -> None:
    graph = _create_v3_media_graph(db)
    version = graph["version"]
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                MediaWorkflowRun(
                    workflow_code="WF-MEDIA-15",
                    project_id=version.project_id,
                    idempotency_key="v3-invalid-workflow-code",
                )
            )
            db.flush()
    run = MediaWorkflowRun(
        workflow_code="WF-MEDIA-14",
        project_id=version.project_id,
        version_id=version.id,
        idempotency_key="v3-valid-workflow-code",
    )
    db.add(run)
    db.flush()
    assert run.status == "queued"
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                ToolExecution(
                    tool_name="run_tests",
                    permission_decision="bogus",
                )
            )
            db.flush()
