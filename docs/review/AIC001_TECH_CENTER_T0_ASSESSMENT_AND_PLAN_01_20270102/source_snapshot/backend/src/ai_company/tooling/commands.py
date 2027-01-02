from __future__ import annotations

import os
import re
import signal
import subprocess
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from ai_company.tooling.workspace import SecureWorkspace, WorkspaceViolation


class CommandDenied(PermissionError):
    """A command, argument, working directory or environment was not permitted."""


class ArgumentKind(str, Enum):
    none = "none"
    paths = "paths"
    branch = "branch"
    message = "message"


@dataclass(frozen=True, slots=True)
class AllowedCommand:
    name: str
    prefix: tuple[str, ...]
    arg_kind: ArgumentKind = ArgumentKind.none
    min_args: int = 0
    max_args: int = 0

    def __post_init__(self) -> None:
        if not self.prefix:
            raise ValueError("command prefix must not be empty")
        if self.min_args < 0 or self.max_args < self.min_args:
            raise ValueError("invalid trailing argument bounds")


@dataclass(frozen=True, slots=True)
class CommandResult:
    argv: tuple[str, ...]
    cwd: str
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False
    shell: bool = False


class CommandPolicy:
    """Structured argv allowlist with controlled argument validation."""

    SHELL_META = (";", "&&", "||", "|", "`", "$(", "\n", "\r", "\x00")
    BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,70}$")

    def __init__(self, commands: Sequence[AllowedCommand]) -> None:
        if not commands:
            raise ValueError("at least one allowed command is required")
        names = [command.name for command in commands]
        if len(names) != len(set(names)):
            raise ValueError("allowed command names must be unique")
        self.commands = tuple(commands)

    def _validate_trailing(
        self,
        command: AllowedCommand,
        trailing: tuple[str, ...],
        workspace: SecureWorkspace,
    ) -> None:
        if not command.min_args <= len(trailing) <= command.max_args:
            raise CommandDenied("argument count is not allowed")
        if command.arg_kind == ArgumentKind.none:
            return
        if any(part.startswith("-") for part in trailing):
            raise CommandDenied("options must be part of the command prefix")
        if command.arg_kind == ArgumentKind.paths:
            for raw in trailing:
                try:
                    resolved = workspace.resolve(raw)
                except WorkspaceViolation as exc:
                    raise CommandDenied(str(exc)) from exc
                if resolved == workspace.root:
                    raise CommandDenied("workspace root cannot be passed as a path")
                if not (resolved.is_file() or resolved.is_dir()):
                    raise CommandDenied("path arguments must be files or directories")
        elif command.arg_kind == ArgumentKind.branch:
            if len(trailing) != 1 or ".." in trailing[0]:
                raise CommandDenied("invalid branch name")
            if not self.BRANCH_PATTERN.fullmatch(trailing[0]):
                raise CommandDenied("invalid branch name")
        elif command.arg_kind == ArgumentKind.message:
            if len(trailing) != 1 or not trailing[0].strip():
                raise CommandDenied("commit message must not be empty")

    def validate(
        self, argv: object, cwd: str, workspace: SecureWorkspace
    ) -> tuple[tuple[str, ...], Path, str]:
        if isinstance(argv, str) or not isinstance(argv, (list, tuple)):
            raise CommandDenied("argv must be a structured list, not a shell string")
        if not argv or not all(isinstance(part, str) and part for part in argv):
            raise CommandDenied("argv must contain non-empty string arguments")
        parts = tuple(argv)
        if any(any(meta in part for meta in self.SHELL_META) for part in parts):
            raise CommandDenied("shell syntax or command combinations are not allowed")
        matched: AllowedCommand | None = None
        for candidate in self.commands:
            if len(parts) >= len(candidate.prefix) and parts[: len(candidate.prefix)] == (
                candidate.prefix
            ):
                matched = candidate
                break
        if matched is None:
            raise CommandDenied("command prefix is not allowlisted")
        self._validate_trailing(matched, parts[len(matched.prefix) :], workspace)
        try:
            resolved_cwd = workspace.resolve(cwd)
        except WorkspaceViolation as exc:
            raise CommandDenied(str(exc)) from exc
        if not resolved_cwd.is_dir():
            raise CommandDenied("working directory must be a directory")
        return parts, resolved_cwd, matched.name


class CommandRunner:
    """Run only validated argv arrays, without a shell and with a clean env."""

    SAFE_ENV = {
        "PATH": os.defpath,
        "LANG": "C",
        "LC_ALL": "C",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONUNBUFFERED": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "cat",
        "PAGER": "cat",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.hooksPath",
        "GIT_CONFIG_VALUE_0": os.devnull,
    }

    def __init__(
        self,
        workspace: SecureWorkspace,
        policy: CommandPolicy,
        *,
        max_timeout_seconds: float = 60,
        max_output_chars: int = 20_000,
    ) -> None:
        self.workspace = workspace
        self.policy = policy
        self.max_timeout_seconds = max_timeout_seconds
        self.max_output_chars = max_output_chars
        self.audit_log: list[dict[str, Any]] = []

    def _audit(
        self,
        *,
        command: str | None,
        allowed: bool,
        cwd: str,
        returncode: int | None = None,
        timed_out: bool = False,
        reason: str | None = None,
    ) -> None:
        self.audit_log.append(
            {
                "command": command,
                "allowed": allowed,
                "cwd": cwd,
                "returncode": returncode,
                "timed_out": timed_out,
                "reason": reason,
                "environment_names": sorted(self.SAFE_ENV),
            }
        )

    def run(
        self,
        argv: Sequence[str],
        *,
        cwd: str = ".",
        timeout_seconds: float | None = None,
    ) -> CommandResult:
        timeout = self.max_timeout_seconds if timeout_seconds is None else timeout_seconds
        if timeout <= 0 or timeout > self.max_timeout_seconds:
            raise ValueError("timeout must be positive and within the runner maximum")
        try:
            parts, resolved_cwd, command_name = self.policy.validate(argv, cwd, self.workspace)
        except (CommandDenied, WorkspaceViolation) as exc:
            self._audit(
                command=(argv[0] if isinstance(argv, (list, tuple)) and argv else None),
                allowed=False,
                cwd=cwd,
                reason=str(exc),
            )
            raise

        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="ai-company-tool-") as temp_home:
            env = dict(self.SAFE_ENV)
            env["HOME"] = temp_home
            env["TMPDIR"] = temp_home
            process = subprocess.Popen(
                list(parts),
                cwd=str(resolved_cwd),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
                start_new_session=True,
            )
            try:
                stdout, stderr = process.communicate(timeout=timeout)
                timed_out = False
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stdout, stderr = process.communicate()
            duration_ms = round((time.monotonic() - started) * 1000)
        result = CommandResult(
            argv=parts,
            cwd=str(resolved_cwd),
            returncode=process.returncode if process.returncode is not None else -9,
            stdout=(stdout or "")[: self.max_output_chars],
            stderr=(stderr or "")[: self.max_output_chars],
            duration_ms=duration_ms,
            timed_out=timed_out,
            shell=False,
        )
        self._audit(
            command=command_name,
            allowed=True,
            cwd=str(resolved_cwd),
            returncode=result.returncode,
            timed_out=result.timed_out,
        )
        return result
