from __future__ import annotations

import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import t2_test_support as support
from ai_company.tooling.sandbox import DockerSandboxRunner, SandboxError

pytestmark = pytest.mark.skipif(
    not support.sandbox_env_configured(),
    reason="需要 Docker 和 T2_SANDBOX_IMAGE_ID",
)


@pytest.fixture
def sandbox_workspace() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="aic001-t2-sandbox-test-", dir="/tmp"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _runner() -> DockerSandboxRunner:
    assert support.T2_SANDBOX_IMAGE_ID
    return DockerSandboxRunner(
        image=support.T2_SANDBOX_IMAGE,
        image_id=support.T2_SANDBOX_IMAGE_ID,
        cpus=1.0,
        memory_mb=256,
        pids_limit=64,
        tmpfs_mb=32,
        max_concurrent=1,
        max_exec_seconds=60,
    )


def test_docker_sandbox_is_non_root_networkless_readonly_and_cleans_up(
    sandbox_workspace: Path,
) -> None:
    probe = "\n".join(
        [
            "import os",
            "import socket",
            "from pathlib import Path",
            "",
            "def test_non_root():",
            "    assert os.geteuid() == 65534",
            "",
            "def test_network_unavailable():",
            "    try:",
            "        socket.create_connection(('1.1.1.1', 80), timeout=1).close()",
            "    except OSError:",
            "        return",
            "    raise AssertionError('network unexpectedly available')",
            "",
            "def test_workspace_is_read_only():",
            "    try:",
            "        Path('/workspace/forbidden-write.txt').write_text('x')",
            "    except OSError:",
            "        return",
            "    raise AssertionError('workspace unexpectedly writable')",
            "",
            "def test_tmp_is_writable():",
            "    target = Path('/tmp/aic001-t2-probe.txt')",
            "    target.write_text('ok')",
            "    assert target.read_text() == 'ok'",
            "",
        ]
    )
    (sandbox_workspace / "test_isolation_probe.py").write_text(probe, encoding="utf-8")
    os.chmod(sandbox_workspace, 0o755)
    result = _runner().run_tests(
        sandbox_workspace,
        ["test_isolation_probe.py"],
        timeout_seconds=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.timed_out is False
    assert result.sandbox["network_mode"] == "none"
    assert result.sandbox["image_id"] == support.T2_SANDBOX_IMAGE_ID
    assert result.sandbox["user"] == "65534:65534"
    assert result.sandbox["read_only_root"] is True
    assert result.sandbox["workspace_read_only"] is True
    assert result.sandbox["container_removed"] is True
    assert result.sandbox["tmpfs"]["/tmp"].startswith("rw,size=32m")
    assert result.sandbox["pids_limit"] == 64
    assert result.sandbox["memory_mb"] == 256


def test_docker_sandbox_rejects_a_workspace_containing_dotenv(
    sandbox_workspace: Path,
) -> None:
    (sandbox_workspace / ".env").write_text("DECOY_ONLY=1\n", encoding="utf-8")
    (sandbox_workspace / "test_dummy.py").write_text(
        "def test_dummy(): assert True\n", encoding="utf-8"
    )
    with pytest.raises(SandboxError, match="sensitive file"):
        _runner().run_tests(sandbox_workspace, ["test_dummy.py"], timeout_seconds=30)


def test_docker_sandbox_rejects_wrong_image_digest(sandbox_workspace: Path) -> None:
    (sandbox_workspace / "test_dummy.py").write_text(
        "def test_dummy(): assert True\n", encoding="utf-8"
    )
    runner = DockerSandboxRunner(
        image=support.T2_SANDBOX_IMAGE,
        image_id="sha256:" + "0" * 64,
        cpus=1.0,
        memory_mb=256,
        pids_limit=64,
        tmpfs_mb=32,
        max_concurrent=1,
        max_exec_seconds=30,
    )
    with pytest.raises(SandboxError, match="digest"):
        runner.run_tests(sandbox_workspace, ["test_dummy.py"], timeout_seconds=30)


def test_docker_sandbox_enforces_the_execution_limit(sandbox_workspace: Path) -> None:
    (sandbox_workspace / "test_slow.py").write_text(
        "import time\n\n\ndef test_slow():\n    time.sleep(4)\n",
        encoding="utf-8",
    )
    os.chmod(sandbox_workspace, 0o755)
    runner = DockerSandboxRunner(
        image=support.T2_SANDBOX_IMAGE,
        image_id=support.T2_SANDBOX_IMAGE_ID,
        cpus=1.0,
        memory_mb=256,
        pids_limit=64,
        tmpfs_mb=32,
        max_concurrent=1,
        max_exec_seconds=1,
    )
    result = runner.run_tests(sandbox_workspace, ["test_slow.py"], timeout_seconds=30)
    assert result.timed_out is True
    assert result.returncode == -9
    assert result.sandbox["container_removed"] is True
