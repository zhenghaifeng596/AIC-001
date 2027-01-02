from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_company.config import PROJECT_ROOT, Settings
from ai_company.tooling.workspace import SecureWorkspace

SANDBOX_USER = "65534:65534"
SANDBOX_MAX_OUTPUT_CHARS = 20_000
SENSITIVE_NAMES = {
    ".env",
    ".envrc",
    ".git-credentials",
    ".netrc",
    ".ssh",
    "id_rsa",
    "id_ed25519",
}
SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".age.key")


class SandboxError(RuntimeError):
    """A T2 code-execution sandbox could not be safely used."""


@dataclass(frozen=True, slots=True)
class SandboxTestResult:
    argv: tuple[str, ...]
    cwd: str
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    sandbox: dict[str, Any]


class DockerSandboxRunner:
    """Run pytest in a short-lived, network-disabled, read-only T2 container.

    The host workspace is mounted read-only at /workspace.  Persistent writes
    are therefore impossible; the only writable filesystem is a size-limited
    /tmp tmpfs.  DeepSeek calls are made by the host application, outside this
    container.  Any failed security inspection removes the container and fails
    closed.
    """

    def __init__(
        self,
        *,
        image: str,
        image_id: str,
        cpus: float,
        memory_mb: int,
        pids_limit: int,
        tmpfs_mb: int,
        max_concurrent: int,
        max_exec_seconds: int,
        docker_executable: str | None = None,
    ) -> None:
        self.image = image
        self.image_id = image_id
        self.cpus = cpus
        self.memory_mb = memory_mb
        self.pids_limit = pids_limit
        self.tmpfs_mb = tmpfs_mb
        self.max_concurrent = max_concurrent
        self.max_exec_seconds = max_exec_seconds
        docker = docker_executable or shutil.which("docker")
        if not docker:
            raise SandboxError("docker executable not found")
        self.docker_executable = str(Path(docker).resolve())

    def _docker(
        self,
        args: list[str],
        *,
        timeout: float = 30,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.docker_executable, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )

    def _image_available(self) -> None:
        result = self._docker(["image", "inspect", "--format", "{{.Id}}", self.image_id])
        if result.returncode != 0 or result.stdout.strip() != self.image_id:
            raise SandboxError("configured T2 sandbox image digest is unavailable or changed")

    def _validate_workspace(self, workspace_root: str | Path) -> Path:
        root = SecureWorkspace(workspace_root).root
        if root == Path(root.anchor) or root == PROJECT_ROOT:
            raise SandboxError("T2 sandbox workspace must be a dedicated directory")
        if root.is_relative_to(PROJECT_ROOT) or PROJECT_ROOT.is_relative_to(root):
            raise SandboxError("T2 sandbox workspace must not be the project source tree")
        if not root.is_dir():
            raise SandboxError("T2 sandbox workspace does not exist")
        for _directory, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = [name for name in dirnames if name != ".git"]
            for name in filenames:
                lowered = name.lower()
                if (
                    lowered in SENSITIVE_NAMES
                    or (lowered.startswith(".env.") and lowered != ".env.example")
                    or lowered.endswith(SENSITIVE_SUFFIXES)
                ):
                    raise SandboxError("sensitive file present in T2 sandbox workspace")
        return root

    def _acquire_slot(self) -> Any:
        lock_dir = Path(tempfile.gettempdir()) / "aic001-t2-sandbox-locks"
        lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        for index in range(self.max_concurrent):
            handle = (lock_dir / f"slot-{index}.lock").open("a+", encoding="utf-8")
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                handle.write(f"{os.getpid()}\n")
                handle.flush()
                return handle
            except BlockingIOError:
                handle.close()
        raise SandboxError("T2 sandbox concurrency limit reached")

    def _inspect_security(self, name: str) -> dict[str, Any]:
        result = self._docker(["inspect", name])
        if result.returncode != 0:
            raise SandboxError("unable to inspect T2 sandbox container")
        try:
            data = json.loads(result.stdout)[0]
        except (json.JSONDecodeError, IndexError, TypeError) as exc:
            raise SandboxError("invalid T2 sandbox inspection result") from exc
        host = data.get("HostConfig") or {}
        config = data.get("Config") or {}
        mounts = data.get("Mounts") or []
        workspace_mounts = [mount for mount in mounts if mount.get("Destination") == "/workspace"]
        expected_nano_cpus = int(self.cpus * 1_000_000_000)
        allowed_env_keys = {
            "PATH",
            "LANG",
            "LC_ALL",
            "GPG_KEY",
            "PYTHON_VERSION",
            "PYTHON_SHA256",
            "PYTHONDONTWRITEBYTECODE",
            "PYTHONNOUSERSITE",
            "PYTHONUNBUFFERED",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
            "HOME",
            "TMPDIR",
        }
        env_keys = {
            entry.split("=", 1)[0]
            for entry in (config.get("Env") or [])
            if isinstance(entry, str) and "=" in entry
        }
        checks = {
            "network_none": host.get("NetworkMode") == "none",
            "read_only_root": host.get("ReadonlyRootfs") is True,
            "non_root": str(config.get("User")) == SANDBOX_USER,
            "cap_drop_all": "ALL" in (host.get("CapDrop") or []),
            "no_new_privileges": "no-new-privileges" in (host.get("SecurityOpt") or []),
            "not_privileged": host.get("Privileged") is False,
            "no_ports": not (host.get("PortBindings") or {}),
            "no_auto_remove": host.get("AutoRemove") is False,
            "pids_limit": host.get("PidsLimit") == self.pids_limit,
            "memory_limit": host.get("Memory") == self.memory_mb * 1024 * 1024,
            "cpu_limit": host.get("NanoCpus") == expected_nano_cpus,
            "tmpfs_limit": host.get("Tmpfs", {}).get("/tmp", "").startswith("rw,size="),
            "workspace_bind_ro": len(workspace_mounts) == 1
            and workspace_mounts[0].get("Type") == "bind"
            and workspace_mounts[0].get("RW") is False,
            "image_digest": data.get("Image") == self.image_id,
            "safe_environment": env_keys <= allowed_env_keys,
        }
        failed = [key for key, value in checks.items() if not value]
        if failed:
            raise SandboxError("T2 sandbox security inspection failed: " + ", ".join(failed))
        return {
            "image_id": data.get("Image"),
            "image": config.get("Image"),
            "user": config.get("User"),
            "network_mode": host.get("NetworkMode"),
            "read_only_root": host.get("ReadonlyRootfs"),
            "workspace_read_only": workspace_mounts[0].get("RW") is False,
            "tmpfs": host.get("Tmpfs"),
            "cpus": self.cpus,
            "memory_mb": self.memory_mb,
            "pids_limit": host.get("PidsLimit"),
            "cap_drop": host.get("CapDrop"),
            "security_opt": host.get("SecurityOpt"),
            "auto_remove": host.get("AutoRemove"),
        }

    @staticmethod
    def _env() -> dict[str, str]:
        return {
            "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "LANG": "C",
            "LC_ALL": "C",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "HOME": "/tmp",
            "TMPDIR": "/tmp",
        }

    def run_tests(
        self,
        workspace_root: str | Path,
        test_paths: list[str] | tuple[str, ...],
        *,
        timeout_seconds: float,
    ) -> SandboxTestResult:
        if not test_paths or len(test_paths) > 8:
            raise SandboxError("invalid T2 sandbox test path count")
        if any(
            not item or item.startswith("-") or "\n" in item or "\x00" in item
            for item in test_paths
        ):
            raise SandboxError("invalid T2 sandbox test path")
        root = self._validate_workspace(workspace_root)
        self._image_available()
        limit = min(float(timeout_seconds), float(self.max_exec_seconds))
        if limit <= 0:
            raise SandboxError("invalid T2 sandbox timeout")
        slot = self._acquire_slot()
        name = "aic001-t2-" + uuid.uuid4().hex[:16]
        created = False
        timed_out = False
        started = time.monotonic()
        stdout = ""
        stderr = ""
        returncode = -1
        metadata: dict[str, Any] = {}
        try:
            env_args: list[str] = []
            for key, value in self._env().items():
                env_args.extend(["--env", f"{key}={value}"])
            create_args = [
                "create",
                "--name",
                name,
                "--network",
                "none",
                "--read-only",
                "--user",
                SANDBOX_USER,
                "--tmpfs",
                f"/tmp:rw,size={self.tmpfs_mb}m,nosuid,nodev",
                "--mount",
                f"type=bind,source={root},target=/workspace,readonly",
                "--workdir",
                "/workspace",
                "--cpus",
                str(self.cpus),
                "--memory",
                f"{self.memory_mb}m",
                "--memory-swap",
                f"{self.memory_mb}m",
                "--pids-limit",
                str(self.pids_limit),
                "--ulimit",
                "nofile=64:64",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--label",
                "aic001.t2.sandbox=true",
                *env_args,
                self.image_id,
                "python",
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                *test_paths,
            ]
            create = self._docker(create_args, timeout=30)
            if create.returncode != 0:
                raise SandboxError("unable to create T2 sandbox container")
            created = True
            metadata = self._inspect_security(name)
            execution_started = time.monotonic()
            start = self._docker(["start", name], timeout=30)
            if start.returncode != 0:
                raise SandboxError("unable to start T2 sandbox container")
            try:
                remaining = limit - (time.monotonic() - execution_started)
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(["docker", "wait", name], limit)
                waited = self._docker(["wait", name], timeout=remaining)
                if waited.returncode != 0 or not waited.stdout.strip():
                    raise SandboxError("unable to wait for T2 sandbox container")
                returncode = int(waited.stdout.strip().splitlines()[-1])
            except subprocess.TimeoutExpired:
                timed_out = True
                returncode = -9
                self._docker(["kill", name], timeout=10)
            logs = self._docker(["logs", name], timeout=10)
            stdout = (logs.stdout or "")[:SANDBOX_MAX_OUTPUT_CHARS]
            stderr = (logs.stderr or "")[:SANDBOX_MAX_OUTPUT_CHARS]
            if timed_out and not stderr:
                stderr = "T2 sandbox execution timed out"
        finally:
            if created:
                self._docker(["rm", "-f", name], timeout=15)
            self._release_slot(slot)
        duration_ms = max(0, round((time.monotonic() - started) * 1000))
        metadata = {**metadata, "container_removed": True, "concurrency_limit": self.max_concurrent}
        return SandboxTestResult(
            argv=("python", "-m", "pytest", "-q", "-p", "no:cacheprovider", *test_paths),
            cwd="container:/workspace",
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            duration_ms=duration_ms,
            timed_out=timed_out,
            sandbox=metadata,
        )

    @staticmethod
    def _release_slot(slot: Any) -> None:
        try:
            fcntl.flock(slot.fileno(), fcntl.LOCK_UN)
        finally:
            slot.close()


def build_sandbox_runner(settings: Settings) -> DockerSandboxRunner | None:
    """Create the T2 sandbox runner only when explicitly configured."""

    if not (
        settings.t2_runtime_enabled
        and settings.t2_tool_loop_enabled
        and settings.t2_sandbox_enabled
    ):
        return None
    if not settings.t2_sandbox_image or not settings.t2_sandbox_image_id:
        return None
    return DockerSandboxRunner(
        image=settings.t2_sandbox_image,
        image_id=settings.t2_sandbox_image_id,
        cpus=settings.t2_sandbox_cpus,
        memory_mb=settings.t2_sandbox_memory_mb,
        pids_limit=settings.t2_sandbox_pids_limit,
        tmpfs_mb=settings.t2_sandbox_tmpfs_mb,
        max_concurrent=settings.t2_sandbox_max_concurrent,
        max_exec_seconds=settings.t2_sandbox_max_exec_seconds,
    )
