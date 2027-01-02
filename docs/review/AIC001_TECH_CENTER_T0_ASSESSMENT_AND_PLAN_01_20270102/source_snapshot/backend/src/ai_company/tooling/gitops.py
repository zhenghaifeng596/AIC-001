from __future__ import annotations

from pathlib import Path

from ai_company.tooling.commands import CommandResult, CommandRunner


class GitOperationError(PermissionError):
    pass


class GitOperations:
    """Small capability-scoped Git operations; no push/merge commands exist."""

    def __init__(self, runner: CommandRunner, git_executable: str) -> None:
        self.runner = runner
        self.git = git_executable

    def init(self) -> CommandResult:
        return self.runner.run([self.git, "init"])

    def status_short(self) -> CommandResult:
        return self.runner.run([self.git, "status", "--short"])

    def diff_stat(self) -> CommandResult:
        return self.runner.run([self.git, "diff", "--stat"])

    def current_branch(self) -> CommandResult:
        return self.runner.run([self.git, "branch", "--show-current"])

    def create_branch(self, name: str) -> CommandResult:
        return self.runner.run([self.git, "checkout", "-b", name])

    def stage(self, relative_path: str) -> CommandResult:
        path = Path(relative_path)
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            raise GitOperationError("refusing to stage secret environment files")
        if any(part in {".git", ".."} for part in path.parts):
            raise GitOperationError("refusing to stage git internals or parent paths")
        return self.runner.run([self.git, "add", "--", relative_path])

    def commit(self, message: str) -> CommandResult:
        return self.runner.run([self.git, "commit", "-m", message])
