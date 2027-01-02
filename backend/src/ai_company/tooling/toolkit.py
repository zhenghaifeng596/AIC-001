from __future__ import annotations

import shutil
import sys
from pathlib import Path

from ai_company.tooling.commands import (
    AllowedCommand,
    ArgumentKind,
    CommandPolicy,
    CommandResult,
    CommandRunner,
)
from ai_company.tooling.gitops import GitOperations
from ai_company.tooling.workspace import SecureWorkspace


def _command_specs(python_executable: str, git_executable: str) -> tuple[AllowedCommand, ...]:
    return (
        AllowedCommand(
            "run_tests",
            (python_executable, "-m", "pytest", "-q"),
            ArgumentKind.paths,
            min_args=1,
            max_args=8,
        ),
        AllowedCommand("git_init", (git_executable, "init")),
        AllowedCommand("git_status", (git_executable, "status", "--short")),
        AllowedCommand("git_diff", (git_executable, "diff", "--stat")),
        AllowedCommand(
            "git_current_branch",
            (git_executable, "branch", "--show-current"),
        ),
        AllowedCommand(
            "git_create_branch",
            (git_executable, "checkout", "-b"),
            ArgumentKind.branch,
            min_args=1,
            max_args=1,
        ),
        AllowedCommand(
            "git_stage",
            (git_executable, "add", "--"),
            ArgumentKind.paths,
            min_args=1,
            max_args=8,
        ),
        AllowedCommand(
            "git_commit",
            (git_executable, "commit", "-m"),
            ArgumentKind.message,
            min_args=1,
            max_args=1,
        ),
    )


class TechCenterToolkit:
    """First-step technical execution capabilities without an API/DB layer."""

    def __init__(
        self,
        root: str | Path,
        *,
        python_executable: str | None = None,
        git_executable: str | None = None,
        max_timeout_seconds: float = 60,
    ) -> None:
        self.workspace = SecureWorkspace(root)
        # Keep the venv entry-point path (do not dereference its symlink): resolving
        # .venv/bin/python to the Homebrew interpreter loses pytest/site-packages.
        self.python_executable = str(
            Path(python_executable or sys.executable).expanduser().absolute()
        )
        git = git_executable or shutil.which("git")
        if not git:
            raise RuntimeError("git executable not found")
        self.git_executable = str(Path(git).resolve())
        self.policy = CommandPolicy(_command_specs(self.python_executable, self.git_executable))
        self.runner = CommandRunner(
            self.workspace,
            self.policy,
            max_timeout_seconds=max_timeout_seconds,
        )
        self.git = GitOperations(self.runner, self.git_executable)

    def run_tests(
        self, test_paths: list[str] | tuple[str, ...], *, timeout_seconds: float | None = None
    ) -> CommandResult:
        return self.runner.run(
            [
                self.python_executable,
                "-m",
                "pytest",
                "-q",
                *test_paths,
            ],
            timeout_seconds=timeout_seconds,
        )
