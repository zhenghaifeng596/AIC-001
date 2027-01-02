from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from ai_company.tooling import (
    CommandDenied,
    SecureWorkspace,
    TechCenterToolkit,
    WorkspaceViolation,
)
from ai_company.tooling.gitops import GitOperationError


def test_secure_workspace_blocks_traversal_and_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside", encoding="utf-8")
    os.symlink(outside, root / "escape")

    workspace = SecureWorkspace(root)
    workspace.write_text("notes/inside.txt", "ok")
    assert workspace.read_text("notes/inside.txt") == "ok"
    for path in ("../outside/secret.txt", "escape/secret.txt", str(outside / "secret.txt")):
        with pytest.raises(WorkspaceViolation):
            workspace.read_text(path)
    with pytest.raises(WorkspaceViolation):
        workspace.write_text("../escape.txt", "x")
    with pytest.raises(WorkspaceViolation):
        workspace.write_text("escape/escape.txt", "x")


def test_command_policy_rejects_shell_combinations_scripts_and_escape(
    tmp_path: Path,
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "test_existing.py").write_text("def test_ok():\n    assert True\n")
    tk = TechCenterToolkit(root)
    (tmp_path / "outside").mkdir()

    denied: list[object] = [
        "pytest -q test_existing.py",
        [tk.python_executable, "-c", "print('script')"],
        [tk.python_executable, "script.py"],
        [tk.python_executable, "-m", "pytest", "-q", "test_existing.py", "&&", "id"],
        [tk.python_executable, "-m", "pytest", "-q", "--rootdir=/"],
        [tk.git_executable, "push"],
        ["curl", "-s", "https://example.com"],
    ]
    for argv in denied:
        with pytest.raises(CommandDenied):
            tk.runner.run(argv)  # type: ignore[arg-type]

    with pytest.raises(CommandDenied):
        tk.runner.run(
            [tk.python_executable, "-m", "pytest", "-q", "test_existing.py"],
            cwd="../outside",
        )
    assert tk.runner.audit_log
    assert all(item["allowed"] is False for item in tk.runner.audit_log)


def test_real_pytest_subprocess_gets_clean_environment_and_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "mock-secret-must-not-leak")
    monkeypatch.setenv("JWT_SECRET", "mock-jwt-must-not-leak")
    tk = TechCenterToolkit(tmp_path)
    tk.workspace.write_text(
        "test_environment.py",
        "import os\n\n"
        "def test_no_secret_environment():\n"
        "    assert 'DEEPSEEK_API_KEY' not in os.environ\n"
        "    assert 'JWT_SECRET' not in os.environ\n\n"
        "def test_math():\n"
        "    assert 1 + 1 == 2\n",
    )
    result = tk.run_tests(["test_environment.py"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.timed_out is False
    assert result.shell is False
    assert "2 passed" in result.stdout
    assert result.cwd == str(tk.workspace.root)
    audit = tk.runner.audit_log[-1]
    assert audit["allowed"] is True and audit["command"] == "run_tests"
    assert "DEEPSEEK_API_KEY" not in audit["environment_names"]


def test_command_timeout_is_enforced_and_audited(tmp_path: Path) -> None:
    tk = TechCenterToolkit(tmp_path)
    tk.workspace.write_text(
        "test_slow.py",
        "import time\n\ndef test_slow():\n    time.sleep(5)\n",
    )
    result = tk.run_tests(["test_slow.py"], timeout_seconds=1.0)
    assert result.timed_out is True
    assert result.returncode != 0
    assert tk.runner.audit_log[-1]["timed_out"] is True


def test_git_init_branch_commit_and_hooks_are_disabled(tmp_path: Path) -> None:
    tk = TechCenterToolkit(tmp_path)
    init_result = tk.git.init()
    assert init_result.returncode == 0, init_result.stderr
    # Repository-local identity is test configuration, not a runner capability.
    for key, value in (("user.name", "AIC-001 Test"), ("user.email", "test@example.invalid")):
        subprocess.run(
            [tk.git_executable, "config", key, value],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\\necho hook-ran > hook-ran.txt\\n", encoding="utf-8")
    hook.chmod(0o755)

    tk.workspace.write_text("hello.txt", "hello\n")
    staged = tk.git.stage("hello.txt")
    assert staged.returncode == 0, staged.stderr
    committed = tk.git.commit("initial V3 step1 test commit")
    assert committed.returncode == 0, committed.stderr
    assert tk.git.status_short().stdout.strip() == ""
    assert tk.git.current_branch().stdout.strip()
    assert tk.git.create_branch("feature/tech-step1").returncode == 0
    assert tk.git.current_branch().stdout.strip() == "feature/tech-step1"
    assert not (tmp_path / "hook-ran.txt").exists()
    assert any(
        item["allowed"] is True and item["command"] == "git_commit" for item in tk.runner.audit_log
    )


def test_git_rejects_secret_files_and_unsafe_branch_names(tmp_path: Path) -> None:
    tk = TechCenterToolkit(tmp_path)
    assert tk.git.init().returncode == 0
    tk.workspace.write_text(".env", "FAKE_SECRET=prefix-only\n")
    with pytest.raises(GitOperationError):
        tk.git.stage(".env")
    with pytest.raises(CommandDenied):
        tk.git.create_branch("../escape")
    assert tk.git.status_short().returncode == 0
    assert not any(
        item["allowed"] is True and item["command"] == "git_stage" for item in tk.runner.audit_log
    )
