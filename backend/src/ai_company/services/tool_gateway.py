from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_company.db.enums import TaskStatus
from ai_company.db.models import Agent, AgentTool, Task, ToolExecution, User
from ai_company.schemas.tools import (
    BRANCH_MUTATION_TOOLS,
    PATH_TOOLS,
    TOOL_NAMES,
    ToolGrantPermissions,
    ToolName,
)
from ai_company.services.technology_center import (
    T2_TOOL_NAMES_BY_ROLE,
    is_t2_execution_slug,
)
from ai_company.tooling import TechCenterToolkit
from ai_company.tooling.commands import CommandDenied
from ai_company.tooling.gitops import GitOperationError
from ai_company.tooling.sandbox import DockerSandboxRunner, SandboxError
from ai_company.tooling.workspace import WorkspaceViolation


class ToolGatewayError(Exception):
    code: str = "tool_gateway_error"


class ToolTaskNotFoundError(ToolGatewayError):
    code = "task_not_found"


class ToolPermissionDenied(ToolGatewayError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    action: str
    mutation: bool = False
    branch_guarded: bool = False


TOOL_SPECS: dict[str, ToolSpec] = {
    "repo.read": ToolSpec("repo.read", "读取授权工作区内的文本文件。", "read"),
    "repo.write": ToolSpec(
        "repo.write",
        "在授权路径与允许分支前缀内写入文本文件。",
        "write",
        mutation=True,
        branch_guarded=True,
    ),
    "tests.run": ToolSpec(
        "tests.run", "在授权路径内运行 pytest（无 shell、受限超时）。", "run_tests"
    ),
    "git.status": ToolSpec("git.status", "查看 git 工作区状态。", "git_status"),
    "git.diff": ToolSpec("git.diff", "查看 git diff --stat。", "git_diff"),
    "git.current_branch": ToolSpec(
        "git.current_branch", "查看当前 git 分支。", "git_current_branch"
    ),
    "git.create_branch": ToolSpec(
        "git.create_branch",
        "在允许分支前缀内创建并切换分支。",
        "git_create_branch",
        mutation=True,
        branch_guarded=True,
    ),
    "git.stage": ToolSpec(
        "git.stage",
        "暂存授权路径内的文件（.env 和密钥类文件禁止）。",
        "git_stage",
        mutation=True,
        branch_guarded=True,
    ),
    "git.commit": ToolSpec(
        "git.commit",
        "在当前允许分支内创建提交。",
        "git_commit",
        mutation=True,
        branch_guarded=True,
    ),
}

assert set(TOOL_SPECS) == set(TOOL_NAMES)


class _NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RepoReadArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=500)


class RepoWriteArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=200_000)


class TestsRunArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paths: list[str] = Field(min_length=1, max_length=8)
    timeout_seconds: float | None = Field(default=None, gt=0, le=60)

    @field_validator("paths")
    @classmethod
    def paths_must_be_single_line(cls, value: list[str]) -> list[str]:
        if any(not item or "\x00" in item or "\n" in item for item in value):
            raise ValueError("test paths must be non-empty single-line strings")
        return value


class GitCreateBranchArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=70)


class GitStageArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=500)


class GitCommitArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=500)


ARGUMENT_MODELS: dict[str, type[BaseModel]] = {
    "repo.read": RepoReadArguments,
    "repo.write": RepoWriteArguments,
    "tests.run": TestsRunArguments,
    "git.status": _NoArguments,
    "git.diff": _NoArguments,
    "git.current_branch": _NoArguments,
    "git.create_branch": GitCreateBranchArguments,
    "git.stage": GitStageArguments,
    "git.commit": GitCommitArguments,
}

GIT_READ_ONLY_METHODS = {
    "git.status": "status_short",
    "git.diff": "diff_stat",
    "git.current_branch": "current_branch",
}


def _sensitive_path(raw_path: str) -> bool:
    path = Path(raw_path)
    parts = {part.lower() for part in path.parts}
    if parts & {".git", ".ssh", "secrets"}:
        return True
    name = path.name.lower()
    if name == ".env" or name == ".envrc" or name == ".git-credentials":
        return True
    if name.startswith(".env.") and name != ".env.example":
        return True
    if name.endswith((".pem", ".key", ".p12")) or name.startswith(("id_rsa", "id_ed25519")):
        return True
    return False


def validate_grant_for_tool(tool_name: str, permissions: ToolGrantPermissions) -> None:
    if tool_name not in TOOL_SPECS:
        raise ValueError("未知工具")
    if tool_name in PATH_TOOLS and not permissions.allowed_paths:
        raise ValueError("该工具需要至少一个 allowed_paths 授权路径")
    if tool_name in BRANCH_MUTATION_TOOLS and not permissions.allowed_branch_prefixes:
        raise ValueError("该工具需要至少一个 allowed_branch_prefixes 授权分支前缀")


def _path_is_within(resolved: Path, base: Path) -> bool:
    return resolved == base or base in resolved.parents


class ToolGateway:
    """Authorize and audit one tool call using AgentTool + task binding.

    The gateway only dispatches the explicitly registered safe capabilities
    implemented by TechCenterToolkit; there is no shell-string or network tool.
    """

    def __init__(
        self,
        db: Session,
        toolkit: TechCenterToolkit,
        sandbox_runner: DockerSandboxRunner | None = None,
        *,
        allow_t2_agents: bool = False,
    ) -> None:
        self.db = db
        self.toolkit = toolkit
        self.sandbox_runner = sandbox_runner
        self.allow_t2_agents = allow_t2_agents

    def _record(
        self,
        *,
        user: User,
        task: Task,
        agent: Agent | None,
        tool_name: str,
        action: str | None,
        decision: str,
        arguments_summary: dict[str, Any],
        result_summary: dict[str, Any] | None = None,
        success: bool | None = None,
        exit_code: int | None = None,
        duration_ms: int | None = None,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> ToolExecution:
        row = ToolExecution(
            task_id=task.id,
            agent_id=agent.id if agent is not None else None,
            requested_by_user_id=user.id,
            tool_name=tool_name,
            action=action,
            permission_decision=decision,
            workspace_path=str(self.toolkit.workspace.root),
            arguments_summary=arguments_summary,
            result_summary=result_summary or {},
            success=success,
            exit_code=exit_code,
            duration_ms=duration_ms,
            started_at=started_at or datetime.now(UTC),
            finished_at=finished_at,
            error_code=error_code,
            error_message=error_message,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def _deny(
        self,
        *,
        user: User,
        task: Task,
        agent: Agent | None,
        tool_name: str,
        arguments_summary: dict[str, Any],
        code: str,
        message: str,
        started_at: datetime,
    ) -> ToolExecution:
        spec = TOOL_SPECS.get(tool_name)
        return self._record(
            user=user,
            task=task,
            agent=agent,
            tool_name=tool_name,
            action=spec.action if spec else None,
            decision="denied",
            arguments_summary=arguments_summary,
            success=False,
            duration_ms=0,
            started_at=started_at,
            finished_at=datetime.now(UTC),
            error_code=code,
            error_message=message[:2000],
        )

    def _can_access_task(self, task: Task, user: User) -> bool:
        return user.role in {"founder", "admin"} or task.created_by_id == user.id

    def _validate_path(
        self, raw_path: str, policy: ToolGrantPermissions, *, must_exist: bool
    ) -> None:
        if _sensitive_path(raw_path):
            raise ToolPermissionDenied("sensitive_path", "该路径属于密钥或 Git 内部路径，禁止访问")
        if not policy.allowed_paths:
            raise ToolPermissionDenied("path_policy_missing", "该授权未配置 allowed_paths")
        try:
            resolved = self.toolkit.workspace.resolve(raw_path, must_exist=must_exist)
            roots = [
                self.toolkit.workspace.resolve(item, must_exist=False)
                for item in policy.allowed_paths
            ]
        except WorkspaceViolation as exc:
            raise ToolPermissionDenied("workspace_path_denied", str(exc)) from exc
        resolved_relative = resolved.relative_to(self.toolkit.workspace.root).as_posix()
        if _sensitive_path(resolved_relative):
            raise ToolPermissionDenied("sensitive_path", "该路径属于密钥或 Git 内部路径，禁止访问")
        if not any(_path_is_within(resolved, root) for root in roots):
            raise ToolPermissionDenied("path_not_allowed", "路径不在授权的 allowed_paths 范围内")

    def _validate_branch(self, policy: ToolGrantPermissions, new_branch: str | None = None) -> None:
        if not policy.allowed_branch_prefixes:
            raise ToolPermissionDenied(
                "branch_policy_missing", "该授权未配置 allowed_branch_prefixes"
            )
        if new_branch is not None:
            branch = new_branch
        else:
            result = self.toolkit.git.current_branch()
            if result.returncode != 0 or not result.stdout.strip():
                raise ToolPermissionDenied(
                    "branch_not_determined", "无法确认当前 git 分支，拒绝变更"
                )
            branch = result.stdout.strip()
        if not any(branch.startswith(prefix) for prefix in policy.allowed_branch_prefixes):
            raise ToolPermissionDenied("branch_not_allowed", "当前/请求分支不在授权前缀内")

    def _validate_grant_policy(self, tool_name: str, raw: object) -> ToolGrantPermissions:
        try:
            policy = ToolGrantPermissions.model_validate(raw)
            validate_grant_for_tool(tool_name, policy)
        except (ValidationError, ValueError) as exc:
            raise ToolPermissionDenied("invalid_grant_policy", "AgentTool 授权策略无效") from exc
        return policy

    @staticmethod
    def _validation_message(exc: ValidationError) -> str:
        details = exc.errors(include_url=False, include_input=False)
        fields = ", ".join(".".join(str(x) for x in item.get("loc", ())) for item in details[:4])
        return f"工具参数校验失败: {fields or 'arguments'}"

    def execute(
        self,
        *,
        user: User,
        task: Task,
        agent: Agent | None,
        tool_name: ToolName,
        arguments: dict[str, Any],
    ) -> ToolExecution:
        started_at = datetime.now(UTC)
        spec = TOOL_SPECS[tool_name]
        summary = self._summarize_arguments(tool_name, arguments)
        base = {
            "user": user,
            "task": task,
            "agent": agent,
            "tool_name": tool_name,
            "arguments_summary": summary,
            "started_at": started_at,
        }
        if not self._can_access_task(task, user):
            return self._deny(**base, code="task_access_denied", message="无权访问该任务")
        if agent is None:
            return self._deny(**base, code="agent_not_found", message="智能体不存在")
        if not agent.is_active:
            return self._deny(**base, code="agent_inactive", message="智能体已停用")
        if task.assigned_agent_id != agent.id:
            return self._deny(**base, code="agent_not_assigned", message="任务未分配给该智能体")
        if task.status not in {TaskStatus.assigned, TaskStatus.running}:
            return self._deny(
                **base, code="task_not_executable", message="任务当前状态不允许执行工具"
            )
        if is_t2_execution_slug(agent.slug) and not self.allow_t2_agents:
            return self._deny(
                **base,
                code="t2_loop_required",
                message="T2 技术角色只能通过受控技术任务工具循环使用工具",
            )
        if is_t2_execution_slug(agent.slug) and tool_name not in T2_TOOL_NAMES_BY_ROLE.get(
            agent.slug, ()
        ):
            return self._deny(
                **base,
                code="t2_role_tool_not_allowed",
                message="该工具不在当前 T2 技术角色获批的工具范围内",
            )
        grant = self.db.scalar(
            select(AgentTool).where(
                AgentTool.agent_id == agent.id,
                AgentTool.tool_name == tool_name,
                AgentTool.is_enabled.is_(True),
            )
        )
        if grant is None:
            return self._deny(**base, code="tool_not_granted", message="该智能体没有启用此工具授权")
        try:
            policy = self._validate_grant_policy(tool_name, grant.permissions)
        except ToolPermissionDenied as exc:
            return self._deny(**base, code=exc.code, message=str(exc))

        allowed_count = (
            self.db.scalar(
                select(func.count())
                .select_from(ToolExecution)
                .where(
                    ToolExecution.task_id == task.id,
                    ToolExecution.agent_id == agent.id,
                    ToolExecution.tool_name == tool_name,
                    ToolExecution.permission_decision == "allowed",
                )
            )
            or 0
        )
        if allowed_count >= policy.max_calls_per_task:
            return self._deny(
                **base,
                code="tool_call_limit_reached",
                message="该任务已用完此工具的允许调用次数",
            )

        try:
            parsed = ARGUMENT_MODELS[tool_name].model_validate(arguments)
            self._validate_tool_arguments(tool_name, parsed, policy)
        except ValidationError as exc:
            return self._deny(
                **base, code="invalid_arguments", message=self._validation_message(exc)
            )
        except ToolPermissionDenied as exc:
            return self._deny(**base, code=exc.code, message=str(exc))

        started_monotonic = time.monotonic()
        try:
            result_summary, exit_code, success = self._dispatch(
                tool_name, parsed, policy, agent=agent
            )
            error_code = None if success else "tool_execution_failed"
            error_message = None if success else "工具执行返回非成功结果"
        except (ToolPermissionDenied, CommandDenied, WorkspaceViolation, GitOperationError) as exc:
            return self._deny(
                **base,
                code=getattr(exc, "code", "tool_execution_denied"),
                message=str(exc),
            )
        except Exception as exc:  # unexpected tool failure is still audited
            result_summary = {"error_type": type(exc).__name__}
            exit_code = None
            success = False
            error_code = "tool_execution_error"
            error_message = f"工具执行异常: {type(exc).__name__}"
        duration_ms = round((time.monotonic() - started_monotonic) * 1000)
        finished_at = datetime.now(UTC)
        return self._record(
            user=user,
            task=task,
            agent=agent,
            tool_name=tool_name,
            action=spec.action,
            decision="allowed",
            arguments_summary=summary,
            result_summary=result_summary,
            success=success,
            exit_code=exit_code,
            duration_ms=duration_ms,
            started_at=started_at,
            finished_at=finished_at,
            error_code=error_code,
            error_message=error_message,
        )

    def _summarize_arguments(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if tool_name == "repo.write":
            content = arguments.get("content")
            return {
                "path": arguments.get("path"),
                "content_chars": len(content) if isinstance(content, str) else None,
            }
        if tool_name == "tests.run":
            return {
                "paths": arguments.get("paths"),
                "timeout_seconds": arguments.get("timeout_seconds"),
            }
        if tool_name == "git.commit":
            return {"message": arguments.get("message")}
        return {key: value for key, value in arguments.items() if key not in {"content"}}

    def _validate_tool_arguments(
        self, tool_name: str, parsed: BaseModel, policy: ToolGrantPermissions
    ) -> None:
        if tool_name == "repo.read":
            assert isinstance(parsed, RepoReadArguments)
            self._validate_path(parsed.path, policy, must_exist=True)
        elif tool_name == "repo.write":
            assert isinstance(parsed, RepoWriteArguments)
            self._validate_path(parsed.path, policy, must_exist=False)
            self._validate_branch(policy)
        elif tool_name == "tests.run":
            assert isinstance(parsed, TestsRunArguments)
            for path in parsed.paths:
                self._validate_path(path, policy, must_exist=True)
            if (
                parsed.timeout_seconds is not None
                and parsed.timeout_seconds > policy.max_timeout_seconds
            ):
                raise ToolPermissionDenied("timeout_exceeds_policy", "请求超时超过授权上限")
        elif tool_name == "git.create_branch":
            assert isinstance(parsed, GitCreateBranchArguments)
            self._validate_branch(policy, new_branch=parsed.name)
        elif tool_name == "git.stage":
            assert isinstance(parsed, GitStageArguments)
            self._validate_path(parsed.path, policy, must_exist=True)
            self._validate_branch(policy)
        elif tool_name == "git.commit":
            self._validate_branch(policy)

    def _dispatch(
        self,
        tool_name: str,
        parsed: BaseModel,
        policy: ToolGrantPermissions,
        *,
        agent: Agent | None,
    ) -> tuple[dict[str, Any], int | None, bool]:
        if tool_name == "repo.read":
            assert isinstance(parsed, RepoReadArguments)
            text = self.toolkit.workspace.read_text(parsed.path, max_bytes=policy.max_read_bytes)
            return (
                {
                    "path": parsed.path,
                    "content": text,
                    "chars": len(text),
                    "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                },
                None,
                True,
            )
        if tool_name == "repo.write":
            assert isinstance(parsed, RepoWriteArguments)
            path = self.toolkit.workspace.write_text(parsed.path, parsed.content)
            return (
                {
                    "path": parsed.path,
                    "bytes_written": len(parsed.content.encode("utf-8")),
                    "sha256": hashlib.sha256(parsed.content.encode("utf-8")).hexdigest(),
                    "file": str(path.relative_to(self.toolkit.workspace.root)),
                },
                None,
                True,
            )
        if tool_name == "tests.run":
            assert isinstance(parsed, TestsRunArguments)
            timeout = min(
                policy.max_timeout_seconds,
                parsed.timeout_seconds
                if parsed.timeout_seconds is not None
                else policy.max_timeout_seconds,
            )
            if agent is not None and is_t2_execution_slug(agent.slug):
                if self.sandbox_runner is None:
                    raise ToolPermissionDenied(
                        "sandbox_required",
                        "T2 技术角色运行测试必须启用并配置隔离沙箱",
                    )
                try:
                    sandbox_result = self.sandbox_runner.run_tests(
                        self.toolkit.workspace.root,
                        parsed.paths,
                        timeout_seconds=timeout,
                    )
                except SandboxError as exc:
                    raise ToolPermissionDenied(
                        "sandbox_unavailable",
                        f"T2 隔离沙箱不可用：{exc}",
                    ) from exc
                summary = {
                    "paths": parsed.paths,
                    "returncode": sandbox_result.returncode,
                    "stdout": sandbox_result.stdout,
                    "stderr": sandbox_result.stderr,
                    "timed_out": sandbox_result.timed_out,
                    "duration_ms": sandbox_result.duration_ms,
                    "sandbox": sandbox_result.sandbox,
                }
                return (
                    summary,
                    sandbox_result.returncode,
                    sandbox_result.returncode == 0 and not sandbox_result.timed_out,
                )
            result = self.toolkit.run_tests(parsed.paths, timeout_seconds=timeout)
            summary = {
                "paths": parsed.paths,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timed_out": result.timed_out,
                "duration_ms": result.duration_ms,
            }
            return summary, result.returncode, result.returncode == 0 and not result.timed_out
        if tool_name in {"git.status", "git.diff", "git.current_branch"}:
            assert isinstance(parsed, _NoArguments)
            result = getattr(self.toolkit.git, GIT_READ_ONLY_METHODS[tool_name])()
            success = result.returncode == 0
            summary = {
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timed_out": result.timed_out,
                "duration_ms": result.duration_ms,
            }
            return summary, result.returncode, success
        if tool_name == "git.create_branch":
            assert isinstance(parsed, GitCreateBranchArguments)
            result = self.toolkit.git.create_branch(parsed.name)
        elif tool_name == "git.stage":
            assert isinstance(parsed, GitStageArguments)
            result = self.toolkit.git.stage(parsed.path)
        elif tool_name == "git.commit":
            assert isinstance(parsed, GitCommitArguments)
            result = self.toolkit.git.commit(parsed.message)
        else:
            raise ToolPermissionDenied("unknown_tool", "未注册的工具")
        success = result.returncode == 0
        summary = {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timed_out": result.timed_out,
            "duration_ms": result.duration_ms,
        }
        return summary, result.returncode, success
