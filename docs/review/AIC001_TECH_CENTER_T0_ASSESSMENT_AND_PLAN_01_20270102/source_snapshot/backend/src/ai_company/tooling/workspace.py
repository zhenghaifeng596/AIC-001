from __future__ import annotations

from pathlib import Path


class WorkspaceViolation(PermissionError):
    """A filesystem path or operation escaped the controlled workspace."""


class SecureWorkspace:
    """Relative file access restricted to a resolved workspace root."""

    def __init__(self, root: str | Path) -> None:
        root_path = Path(root).expanduser()
        try:
            resolved = root_path.resolve(strict=True)
        except (FileNotFoundError, RuntimeError) as exc:
            raise WorkspaceViolation("workspace root must exist and be resolvable") from exc
        if not resolved.is_dir():
            raise WorkspaceViolation("workspace root must be a directory")
        self.root = resolved

    def _inside(self, path: Path) -> bool:
        return path == self.root or self.root in path.parents

    def resolve(self, relative: str, *, must_exist: bool = True) -> Path:
        if not isinstance(relative, str) or "\x00" in relative:
            raise WorkspaceViolation("path must be a valid string")
        candidate = self.root / relative
        if Path(relative).is_absolute():
            raise WorkspaceViolation("absolute paths are not allowed")
        try:
            resolved = candidate.resolve(strict=must_exist)
        except (FileNotFoundError, RuntimeError) as exc:
            raise WorkspaceViolation("path cannot be resolved") from exc
        if not self._inside(resolved):
            raise WorkspaceViolation("path escapes the workspace")
        return resolved

    def read_text(self, relative: str, *, max_bytes: int = 1_000_000) -> str:
        path = self.resolve(relative)
        data = path.read_bytes()
        if len(data) > max_bytes:
            raise WorkspaceViolation("file exceeds the configured read limit")
        return data.decode("utf-8")

    def write_text(self, relative: str, content: str) -> Path:
        path = self.resolve(relative, must_exist=False)
        if path == self.root:
            raise WorkspaceViolation("cannot write to workspace root")
        if path.is_symlink():
            raise WorkspaceViolation("refusing to write through a symlink")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path
