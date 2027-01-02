"""A5 D5-1 read-only health probes.

This module only reads: it never writes a heartbeat, takes a worker lock, or
changes database settings.  The database readiness probe is deliberately
separate from the application's pooled ``SessionDep`` so a busy pool cannot
turn a readiness check into a 30 second checkout wait.
"""

from __future__ import annotations

import asyncio
import errno
import json
import os
import stat
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID
from weakref import ReferenceType, ref

import psycopg

from ai_company.config import PROJECT_ROOT, Settings

_HEARTBEAT_RELATIVE_PATH = "runtime/a5/worker_heartbeat.json"
_HEARTBEAT_DIRECTORIES = ("runtime", "a5")
_HEARTBEAT_FILENAME = "worker_heartbeat.json"
_MAX_HEARTBEAT_BYTES = 4096
_DIRECTORY_OPEN_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_FILE_OPEN_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
_SPECIAL_MODE_BITS = stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX
_WORKER_STATES = frozenset({"running", "stopped"})


class ReadinessLimitMismatchError(RuntimeError):
    """Raised when one event loop requests two different readiness limits."""


@dataclass(frozen=True)
class _ReadinessSemaphoreSlot:
    loop_ref: ReferenceType[asyncio.AbstractEventLoop]
    limit: int
    semaphore_ref: ReferenceType[asyncio.Semaphore]


_readiness_semaphores: dict[int, _ReadinessSemaphoreSlot] = {}
_readiness_semaphore_lock = threading.Lock()


def _readiness_semaphore(limit: int) -> asyncio.Semaphore:
    """Return the per-process, per-event-loop readiness limiter."""

    loop = asyncio.get_running_loop()
    key = id(loop)
    with _readiness_semaphore_lock:
        for dead_key, dead_slot in list(_readiness_semaphores.items()):
            if dead_slot.loop_ref() is None:
                del _readiness_semaphores[dead_key]
        slot = _readiness_semaphores.get(key)
        if slot is not None and slot.loop_ref() is not loop:
            del _readiness_semaphores[key]
            slot = None
        if slot is None:
            semaphore = asyncio.Semaphore(limit)
            _readiness_semaphores[key] = _ReadinessSemaphoreSlot(
                loop_ref=ref(loop),
                limit=limit,
                semaphore_ref=ref(semaphore),
            )
            return semaphore
        if slot.limit != limit:
            raise ReadinessLimitMismatchError(
                "readiness concurrency limit changed within an event loop"
            )
        semaphore = slot.semaphore_ref()
        if semaphore is None:
            semaphore = asyncio.Semaphore(limit)
            _readiness_semaphores[key] = _ReadinessSemaphoreSlot(
                loop_ref=slot.loop_ref,
                limit=slot.limit,
                semaphore_ref=ref(semaphore),
            )
        return semaphore


@dataclass(frozen=True)
class DatabaseReadinessResult:
    ok: bool
    reason: str | None


@dataclass(frozen=True)
class WorkerReadinessResult:
    state: str
    ok: bool
    reason: str | None
    evaluated: bool = True
    last_seen_at: datetime | None = None
    age_seconds: float | None = None


def _worker_failure(
    state: str,
    reason: str,
    *,
    last_seen_at: datetime | None = None,
    age_seconds: float | None = None,
) -> WorkerReadinessResult:
    return WorkerReadinessResult(
        state=state,
        ok=False,
        reason=reason,
        last_seen_at=last_seen_at,
        age_seconds=age_seconds,
    )


def _psycopg_conninfo(database_url: str) -> str:
    """Convert the SQLAlchemy psycopg URL form to a libpq conninfo URL."""

    prefix = "postgresql+psycopg://"
    if database_url.startswith(prefix):
        return "postgresql://" + database_url.removeprefix(prefix)
    return database_url


async def check_database_readiness(settings: Settings) -> DatabaseReadinessResult:
    """Probe the database with an independent, short-lived async connection.

    Timeout layers are deliberately independent and documented in D5-1:
    libpq connect timeout (2s by default), a transaction-local
    ``statement_timeout`` (2000ms), and an async client deadline (3.0s).
    No shared engine/pool or database-global setting is modified.
    """

    connection: psycopg.AsyncConnection | None = None
    cleanup_failed = False
    try:
        async with asyncio.timeout(settings.db_readiness_total_timeout_seconds):
            # Slot wait is inside the same 3 second deadline.
            semaphore = _readiness_semaphore(
                settings.db_readiness_max_concurrent_requests
            )
            async with semaphore:
                try:
                    connection = await psycopg.AsyncConnection.connect(
                        _psycopg_conninfo(settings.database_url),
                        connect_timeout=settings.db_readiness_connect_timeout_seconds,
                    )
                    async with connection.transaction():
                        # Keep this probe read-only and local to its transaction.
                        await connection.execute("SET TRANSACTION READ ONLY")
                        await connection.execute(
                            "SELECT set_config('statement_timeout', %s, true)",
                            (f"{settings.db_readiness_statement_timeout_ms}ms",),
                        )
                        await connection.execute("SELECT 1")
                finally:
                    # Disown before awaiting close so no path retries it outside.
                    closing = connection
                    connection = None
                    if closing is not None:
                        try:
                            await closing.close()
                        except Exception:
                            cleanup_failed = True
        if cleanup_failed:
            return DatabaseReadinessResult(ok=False, reason="database_unavailable")
        return DatabaseReadinessResult(ok=True, reason=None)
    except ReadinessLimitMismatchError:
        return DatabaseReadinessResult(ok=False, reason="database_unavailable")
    except TimeoutError:
        return DatabaseReadinessResult(ok=False, reason="database_timeout")
    except psycopg.errors.ConnectionTimeout:
        return DatabaseReadinessResult(ok=False, reason="database_timeout")
    except psycopg.errors.QueryCanceled:
        return DatabaseReadinessResult(ok=False, reason="database_timeout")
    except (psycopg.Error, OSError):
        return DatabaseReadinessResult(ok=False, reason="database_unavailable")


def _parse_heartbeat_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(UTC)


def _validate_heartbeat_payload(
    payload: object,
    settings: Settings,
    *,
    now: datetime,
) -> WorkerReadinessResult:
    if not isinstance(payload, dict):
        return _worker_failure("corrupt", "worker_corrupt")

    schema_version = payload.get("schema_version")
    if type(schema_version) is not int or schema_version != 1:
        return _worker_failure("corrupt", "worker_corrupt")
    state = payload.get("state")
    if not isinstance(state, str) or state not in _WORKER_STATES:
        return _worker_failure("corrupt", "worker_corrupt")
    pid = payload.get("pid")
    if type(pid) is not int or pid <= 0:
        return _worker_failure("corrupt", "worker_corrupt")

    worker_id = payload.get("worker_id")
    instance_id = payload.get("instance_id")
    if not isinstance(worker_id, str) or not worker_id:
        return _worker_failure("corrupt", "worker_identity_mismatch")
    if not isinstance(instance_id, str) or not instance_id:
        return _worker_failure("corrupt", "worker_identity_mismatch")
    try:
        UUID(instance_id)
    except (ValueError, AttributeError):
        return _worker_failure("corrupt", "worker_identity_mismatch")

    started_at = _parse_heartbeat_time(payload.get("started_at"))
    last_seen_at = _parse_heartbeat_time(payload.get("last_seen_at"))
    if started_at is None or last_seen_at is None:
        return _worker_failure("corrupt", "worker_time_invalid")
    if last_seen_at > now + timedelta(seconds=settings.worker_heartbeat_future_skew_seconds):
        return _worker_failure("corrupt", "worker_time_invalid")
    if started_at > now + timedelta(seconds=settings.worker_heartbeat_future_skew_seconds):
        return _worker_failure("corrupt", "worker_time_invalid")
    if started_at > last_seen_at:
        return _worker_failure("corrupt", "worker_time_invalid")

    age_seconds = round(max(0.0, (now - last_seen_at).total_seconds()), 3)
    if worker_id != settings.worker_expected_id:
        return _worker_failure(
            "identity_mismatch",
            "worker_identity_mismatch",
            last_seen_at=last_seen_at,
            age_seconds=age_seconds,
        )
    if state == "stopped":
        return _worker_failure(
            "stopped",
            "worker_stopped",
            last_seen_at=last_seen_at,
            age_seconds=age_seconds,
        )
    if age_seconds > settings.worker_heartbeat_stale_seconds:
        return _worker_failure(
            "stale",
            "worker_stale",
            last_seen_at=last_seen_at,
            age_seconds=age_seconds,
        )
    return WorkerReadinessResult(
        state="healthy",
        ok=True,
        reason=None,
        last_seen_at=last_seen_at,
        age_seconds=age_seconds,
    )


def _read_heartbeat_bytes(fd: int) -> bytes | None:
    chunks: list[bytes] = []
    remaining = _MAX_HEARTBEAT_BYTES + 1
    while remaining > 0:
        chunk = os.read(fd, remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    data = b"".join(chunks)
    if len(data) > _MAX_HEARTBEAT_BYTES:
        return None
    return data


def read_worker_heartbeat(
    settings: Settings,
    *,
    now: datetime | None = None,
) -> WorkerReadinessResult:
    """Read and validate the D2 heartbeat without following path symlinks.

    The directory and file are opened with ``dir_fd`` and ``O_NOFOLLOW``;
    ownership/mode/type/size are checked with ``fstat`` on the same opened
    descriptors.  This avoids a check-then-open replacement race.
    """

    if settings.worker_heartbeat_path != _HEARTBEAT_RELATIVE_PATH:
        return _worker_failure("corrupt", "worker_path_unsafe")
    if not settings.worker_expected_id or not settings.worker_expected_id.strip():
        return _worker_failure("unknown", "worker_unconfigured")

    now_utc = now or datetime.now(UTC)
    if now_utc.tzinfo is None or now_utc.utcoffset() is None:
        return _worker_failure("unknown", "worker_time_invalid")
    now_utc = now_utc.astimezone(UTC)
    expected_uid = os.geteuid()
    open_fds: list[int] = []
    try:
        root_fd = os.open(PROJECT_ROOT, _DIRECTORY_OPEN_FLAGS)
        open_fds.append(root_fd)
        parent_fd = root_fd
        for directory in _HEARTBEAT_DIRECTORIES:
            directory_fd = os.open(directory, _DIRECTORY_OPEN_FLAGS, dir_fd=parent_fd)
            open_fds.append(directory_fd)
            directory_stat = os.fstat(directory_fd)
            if not stat.S_ISDIR(directory_stat.st_mode):
                return _worker_failure("corrupt", "worker_path_unsafe")
            if directory_stat.st_uid != expected_uid:
                return _worker_failure("identity_mismatch", "worker_owner_mismatch")
            if stat.S_IMODE(directory_stat.st_mode) != 0o700:
                return _worker_failure("corrupt", "worker_permissions_invalid")
            if directory_stat.st_mode & _SPECIAL_MODE_BITS:
                return _worker_failure("corrupt", "worker_permissions_invalid")
            parent_fd = directory_fd

        file_fd = os.open(_HEARTBEAT_FILENAME, _FILE_OPEN_FLAGS, dir_fd=parent_fd)
        open_fds.append(file_fd)
        file_stat = os.fstat(file_fd)
        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_nlink != 1:
            return _worker_failure("corrupt", "worker_corrupt")
        if file_stat.st_uid != expected_uid:
            return _worker_failure("identity_mismatch", "worker_owner_mismatch")
        if stat.S_IMODE(file_stat.st_mode) != 0o600:
            return _worker_failure("corrupt", "worker_permissions_invalid")
        if file_stat.st_mode & _SPECIAL_MODE_BITS:
            return _worker_failure("corrupt", "worker_permissions_invalid")
        if file_stat.st_size == 0:
            return _worker_failure("corrupt", "worker_corrupt")
        if file_stat.st_size > _MAX_HEARTBEAT_BYTES:
            return _worker_failure("corrupt", "worker_too_large")

        data = _read_heartbeat_bytes(file_fd)
        if data is None:
            return _worker_failure("corrupt", "worker_too_large")
        if not data:
            return _worker_failure("corrupt", "worker_corrupt")
        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return _worker_failure("corrupt", "worker_corrupt")
        return _validate_heartbeat_payload(payload, settings, now=now_utc)
    except FileNotFoundError:
        return _worker_failure("missing", "worker_missing")
    except PermissionError:
        return _worker_failure("corrupt", "worker_permissions_invalid")
    except NotADirectoryError:
        return _worker_failure("corrupt", "worker_path_unsafe")
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            return _worker_failure("corrupt", "worker_path_unsafe")
        return _worker_failure("corrupt", "worker_corrupt")
    finally:
        for fd in reversed(open_fds):
            try:
                os.close(fd)
            except OSError:
                pass
