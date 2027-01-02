"""T3-A encrypted PostgreSQL backup and isolated restore drill tooling.

The tool uses PostgreSQL 18 client binaries already present in the image and
OpenSSL for authenticated-at-rest backup encryption. Backup private keys are
read from files; they are never logged or passed as command-line arguments.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import hmac
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

BACKUP_PREFIX = "t3a_backup_"
STATE_FILENAME = "backup-state.json"

DATABASE_URL_FILE = os.environ.get("T3A_DATABASE_URL_FILE", "/run/secrets/database_url_backup")
BACKUP_DIR = Path(os.environ.get("T3A_BACKUP_DIR", "/backupmedia"))
STATE_DIR = Path(os.environ.get("T3A_BACKUP_STATE_DIR", "/var/lib/t3a/backup-state"))
ENC_KEY_FILE = os.environ.get("T3A_BACKUP_ENC_KEY_FILE", "/run/secrets/backup_enc_key")
MAC_KEY_FILE = os.environ.get("T3A_BACKUP_MAC_KEY_FILE", "/run/secrets/backup_mac_key")
BACKUP_INTERVAL_SECONDS = int(os.environ.get("T3A_BACKUP_INTERVAL_SECONDS", "86400"))
BACKUP_INITIAL_DELAY_SECONDS = int(os.environ.get("T3A_BACKUP_INITIAL_DELAY_SECONDS", "30"))
BACKUP_RETENTION = int(os.environ.get("T3A_BACKUP_RETENTION", "7"))
RESTORE_DATABASE_URL_FILE = os.environ.get(
    "T3A_RESTORE_DATABASE_URL_FILE", "/run/secrets/restore_database_url"
)
RESTORE_BACKUP_ID = os.environ.get("T3A_RESTORE_BACKUP_ID", "")


class BackupError(RuntimeError):
    """A controlled backup/restore failure with a non-secret error code."""


def _now() -> datetime:
    return datetime.now(UTC)


def _epoch() -> float:
    return time.time()


def _iso(epoch: float | None = None) -> str:
    current = _now() if epoch is None else datetime.fromtimestamp(epoch, tz=UTC)
    return current.isoformat().replace("+00:00", "Z")


def _print_event(event: str, **fields: object) -> None:
    print(
        json.dumps(
            {"event": event, **_fields_json_safe(fields)},
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ),
        flush=True,
    )


def _fields_json_safe(fields: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in fields.items()}


def _secrets_for_redaction() -> list[str]:
    values: list[str] = []
    for path in (DATABASE_URL_FILE, RESTORE_DATABASE_URL_FILE):
        try:
            raw = Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            continue
        try:
            parsed = urlsplit(_postgres_url(raw))
            if parsed.password:
                values.append(unquote(parsed.password))
        except ValueError:
            pass
    return values


def _redact(text: str, secrets: list[str] | None = None) -> str:
    redacted = text
    for secret in secrets or []:
        if secret:
            redacted = redacted.replace(secret, "<redacted>")
    redacted = re.sub(
        r"postgresql(?:\+psycopg)?://[^@\s]+@",
        "postgresql://<redacted>@",
        redacted,
    )
    redacted = re.sub(r"(?i)(password\s*[=:]\s*)\S+", r"\1<redacted>", redacted)
    return redacted[:2000]


def _postgres_url(value: str) -> str:
    if value.startswith("postgresql+psycopg://"):
        return "postgresql://" + value.removeprefix("postgresql+psycopg://")
    if value.startswith("postgresql://"):
        return value
    raise BackupError("database_url_invalid")


def _connection_env(url_file: str) -> dict[str, str]:
    try:
        raw = Path(url_file).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise BackupError("database_url_file_unreadable") from exc
    try:
        parsed = urlsplit(_postgres_url(raw))
    except ValueError as exc:
        raise BackupError("database_url_invalid") from exc
    if not parsed.hostname or not parsed.username or not parsed.path.strip("/"):
        raise BackupError("database_url_incomplete")
    env = os.environ.copy()
    env.update(
        {
            "PGHOST": parsed.hostname,
            "PGPORT": str(parsed.port or 5432),
            "PGUSER": unquote(parsed.username),
            "PGPASSWORD": unquote(parsed.password or ""),
            "PGDATABASE": parsed.path.lstrip("/"),
            "PGTZ": "UTC",
            "PGCONNECT_TIMEOUT": "10",
            "PGOPTIONS": "-c timezone=UTC -c datestyle=ISO,MDY -c intervalstyle=postgres",
        }
    )
    return env


def _run(
    args: list[str],
    *,
    env: dict[str, str],
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        args,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and completed.returncode != 0:
        raise BackupError(f"command_failed:{Path(args[0]).name}:{completed.returncode}")
    return completed


def _load_hex_key(path: str) -> bytes:
    try:
        value = Path(path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise BackupError("key_file_unreadable") from exc
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise BackupError("key_file_invalid")
    return bytes.fromhex(value)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_file_and_size(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _write_json_atomic(path: Path, payload: dict[str, Any], mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    try:
        data = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        )
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _current_state() -> dict[str, Any]:
    existing = _read_json(STATE_DIR / STATE_FILENAME) or {}
    return {
        "schema_version": 1,
        "last_attempt_epoch": existing.get("last_attempt_epoch"),
        "last_attempt_success": existing.get("last_attempt_success"),
        "last_success_epoch": existing.get("last_success_epoch"),
        "last_failure_epoch": existing.get("last_failure_epoch"),
        "latest_backup": existing.get("latest_backup"),
        "latest_manifest": existing.get("latest_manifest"),
        "latest_manifest_sha256": existing.get("latest_manifest_sha256"),
        "ciphertext_bytes": existing.get("ciphertext_bytes"),
        "last_error": existing.get("last_error"),
    }


def _save_state(state: dict[str, Any]) -> None:
    _write_json_atomic(STATE_DIR / STATE_FILENAME, state)


def _table_list(env: dict[str, str]) -> list[str]:
    completed = _run(
        [
            "psql",
            "-At",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            (
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' AND table_type='BASE TABLE' "
                "ORDER BY table_name"
            ),
        ],
        env=env,
    )
    tables: list[str] = []
    for line in completed.stdout.splitlines():
        name = line.strip()
        if not name:
            continue
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise BackupError("unexpected_table_name")
        tables.append(name)
    if not tables:
        raise BackupError("no_application_tables")
    return tables


def _table_fingerprint(env: dict[str, str], table: str) -> tuple[int, str]:
    query = (
        "SELECT count(*)::bigint, "
        "encode(sha256(convert_to(coalesce("
        "string_agg(row_to_json(t)::text, E'\\n' ORDER BY row_to_json(t)::text COLLATE \"C\"),"
        "''), 'UTF8')), 'hex') "
        f'FROM public."{table}" AS t'
    )
    completed = _run(["psql", "-At", "-F", "\t", "-v", "ON_ERROR_STOP=1", "-c", query], env=env)
    output = completed.stdout.strip()
    fields = output.split("\t")
    if len(fields) != 2 or not fields[0].isdigit() or len(fields[1]) != 64:
        raise BackupError("fingerprint_invalid")
    return int(fields[0]), fields[1]


def _fingerprint_database(env: dict[str, str]) -> tuple[list[str], int]:
    lines: list[str] = []
    total_rows = 0
    for table in _table_list(env):
        rows, digest = _table_fingerprint(env, table)
        lines.append(f"{table}\t{rows}\t{digest}")
        total_rows += rows
    return lines, total_rows


def _scalar(env: dict[str, str], query: str) -> str:
    completed = _run(["psql", "-At", "-v", "ON_ERROR_STOP=1", "-c", query], env=env)
    return completed.stdout.strip()


def _dump_version(env: dict[str, str]) -> str:
    completed = _run(["pg_dump", "--version"], env=env, check=False)
    return completed.stdout.strip() or "unknown"


def _openssl(args: list[str], env: dict[str, str]) -> None:
    completed = subprocess.run(
        ["openssl", *args],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise BackupError("openssl_failed")


def _encrypt_backup(
    plaintext: Path,
    ciphertext: Path,
    encryption_key_file: str,
    mac_key: bytes,
) -> str:
    _openssl(
        [
            "enc",
            "-aes-256-cbc",
            "-salt",
            "-pbkdf2",
            "-iter",
            "200000",
            "-md",
            "sha256",
            "-in",
            str(plaintext),
            "-out",
            str(ciphertext),
            "-pass",
            f"file:{encryption_key_file}",
        ],
        os.environ.copy(),
    )
    digest = hmac.new(mac_key, digestmod=hashlib.sha256)
    with ciphertext.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _decrypt_backup(
    ciphertext: Path,
    plaintext: Path,
    encryption_key_file: str,
    mac_key: bytes,
    expected_hmac: str,
) -> None:
    actual = hmac.new(mac_key, digestmod=hashlib.sha256)
    with ciphertext.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            actual.update(chunk)
    if not hmac.compare_digest(actual.hexdigest(), expected_hmac):
        raise BackupError("ciphertext_hmac_mismatch")
    _openssl(
        [
            "enc",
            "-d",
            "-aes-256-cbc",
            "-pbkdf2",
            "-iter",
            "200000",
            "-md",
            "sha256",
            "-in",
            str(ciphertext),
            "-out",
            str(plaintext),
            "-pass",
            f"file:{encryption_key_file}",
        ],
        os.environ.copy(),
    )


def _backup_id() -> str:
    return _now().strftime("%Y%m%dT%H%M%S%fZ")


def _backup_files(backup_id: str) -> dict[str, Path]:
    return {
        "dump": BACKUP_DIR / f"{BACKUP_PREFIX}{backup_id}.dump.enc",
        "manifest": BACKUP_DIR / f"{BACKUP_PREFIX}{backup_id}.manifest.json",
        "fingerprint": BACKUP_DIR / f"{BACKUP_PREFIX}{backup_id}.data-fingerprint.tsv",
    }


def _prune_backups() -> int:
    if BACKUP_RETENTION < 1:
        raise BackupError("invalid_backup_retention")
    manifests = sorted(BACKUP_DIR.glob(f"{BACKUP_PREFIX}*.manifest.json"))
    keep = BACKUP_RETENTION
    removed = 0
    for manifest in manifests[:-keep] if len(manifests) > keep else []:
        match = re.fullmatch(
            rf"{re.escape(BACKUP_PREFIX)}([0-9A-Za-z]+)\.manifest\.json",
            manifest.name,
        )
        if not match:
            continue
        backup_id = match.group(1)
        for path in _backup_files(backup_id).values():
            try:
                path.unlink()
                removed += 1
            except FileNotFoundError:
                pass
            except OSError:
                # Retention failures are reported through the backup tool log but
                # do not invalidate the backup that was just written.
                _print_event(
                    "t3a_backup_retention_warning",
                    file=path.name,
                )
    return removed


def _attempt_backup() -> dict[str, Any]:
    started = _epoch()
    state = _current_state()
    state["last_attempt_epoch"] = started
    state["last_attempt_success"] = False
    run_secrets = _secrets_for_redaction()
    temp_dir = Path(tempfile.mkdtemp(prefix="t3a-backup-", dir="/tmp"))
    backup_id = _backup_id()
    files = _backup_files(backup_id)
    try:
        if not BACKUP_DIR.is_dir():
            raise BackupError("backup_directory_missing")
        env = _connection_env(DATABASE_URL_FILE)
        database_name = env["PGDATABASE"]
        encryption_key = _load_hex_key(ENC_KEY_FILE)
        mac_key = _load_hex_key(MAC_KEY_FILE)
        del encryption_key  # the encryption key is only consumed by OpenSSL
        _print_event(
            "t3a_backup_started",
            backup_id=backup_id,
            database=database_name,
        )

        plaintext = temp_dir / "backup.dump"
        encrypted = temp_dir / "backup.dump.enc"
        dump = subprocess.run(
            [
                "pg_dump",
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                f"--file={plaintext}",
            ],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        if dump.returncode != 0:
            _print_event(
                "t3a_backup_command_failed",
                command="pg_dump",
                detail=_redact(dump.stderr, run_secrets),
            )
            raise BackupError(f"pg_dump_failed:{dump.returncode}")

        plaintext_sha256, plaintext_bytes = _sha256_file_and_size(plaintext)
        listing = _run(["pg_restore", "--list", str(plaintext)], env=env, check=False)
        if listing.returncode != 0 or "Archive" not in listing.stdout:
            raise BackupError("pg_restore_list_failed")

        hmac_sha256 = _encrypt_backup(
            plaintext,
            encrypted,
            ENC_KEY_FILE,
            mac_key,
        )
        ciphertext_sha256, ciphertext_bytes = _sha256_file_and_size(encrypted)

        # Verify the written ciphertext can be authenticated and decrypted back
        # to exactly the plaintext digest before it is published.
        recheck_dir = Path(tempfile.mkdtemp(prefix="t3a-backup-check-", dir="/tmp"))
        try:
            recheck = recheck_dir / "backup.dump"
            _decrypt_backup(
                encrypted,
                recheck,
                ENC_KEY_FILE,
                mac_key,
                hmac_sha256,
            )
            if _sha256_file_and_size(recheck) != (plaintext_sha256, plaintext_bytes):
                raise BackupError("decrypt_verification_failed")
        finally:
            shutil.rmtree(recheck_dir, ignore_errors=True)

        fingerprint_rows, total_rows = _fingerprint_database(env)
        fingerprint_data = ("\n".join(fingerprint_rows) + "\n").encode("utf-8")
        fingerprint_sha256 = hashlib.sha256(fingerprint_data).hexdigest()
        alembic_version = _scalar(env, "SELECT version_num FROM public.alembic_version LIMIT 1")
        if not re.fullmatch(r"[0-9A-Za-z_]+", alembic_version):
            raise BackupError("alembic_version_unreadable")

        created = _now()
        manifest: dict[str, Any] = {
            "schema_version": 1,
            "product": "AIC-001 T3-A",
            "backup_id": backup_id,
            "created_at": created.isoformat().replace("+00:00", "Z"),
            "created_epoch": created.timestamp(),
            "database": database_name,
            "pg_dump_version": _dump_version(env),
            "archive_format": "postgresql-custom",
            "encrypted_file": files["dump"].name,
            "fingerprint_file": files["fingerprint"].name,
            "encryption": "AES-256-CBC with PBKDF2-HMAC-SHA256 (200000 iterations)",
            "authentication": "HMAC-SHA256 over ciphertext with a separate key (encrypt-then-MAC)",
            "plaintext_sha256": plaintext_sha256,
            "plaintext_bytes": plaintext_bytes,
            "cipher_hmac_sha256": hmac_sha256,
            "ciphertext_sha256": ciphertext_sha256,
            "ciphertext_bytes": ciphertext_bytes,
            "alembic_version": alembic_version,
            "table_count": len(fingerprint_rows),
            "total_rows": total_rows,
            "fingerprint_sha256": fingerprint_sha256,
            "backup_self_check": "passed_decrypt_and_pg_restore_list",
            "restore_drill": "not_verified_by_backup_self_check",
            "note": "This manifest does not assert that a restore drill passed.",
        }

        manifest_data = (
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        manifest_sha256 = hashlib.sha256(manifest_data).hexdigest()

        staging = {
            "dump": BACKUP_DIR / f".{files['dump'].name}.incomplete",
            "manifest": BACKUP_DIR / f".{files['manifest'].name}.incomplete",
            "fingerprint": BACKUP_DIR / f".{files['fingerprint'].name}.incomplete",
        }
        staging["dump"].write_bytes(encrypted.read_bytes())
        staging["fingerprint"].write_bytes(fingerprint_data)
        staging["manifest"].write_bytes(manifest_data)
        os.replace(staging["fingerprint"], files["fingerprint"])
        os.replace(staging["manifest"], files["manifest"])
        os.replace(staging["dump"], files["dump"])
        for path in files.values():
            os.chmod(path, 0o600 if path == files["dump"] else 0o644)

        removed = _prune_backups()

        completed = _epoch()
        state.update(
            {
                "last_attempt_epoch": started,
                "last_attempt_success": True,
                "last_attempt_duration_seconds": completed - started,
                "last_success_epoch": completed,
                "last_error": None,
                "latest_backup": files["dump"].name,
                "latest_manifest": files["manifest"].name,
                "latest_manifest_sha256": manifest_sha256,
                "ciphertext_bytes": ciphertext_bytes,
            }
        )
        _save_state(state)
        result = {
            "backup_id": backup_id,
            "encrypted_file": files["dump"].name,
            "manifest_file": files["manifest"].name,
            "ciphertext_bytes": ciphertext_bytes,
            "plaintext_bytes": plaintext_bytes,
            "table_count": len(fingerprint_rows),
            "total_rows": total_rows,
            "alembic_version": alembic_version,
            "duration_seconds": round(completed - started, 3),
            "retention_removed": removed,
        }
        _print_event("t3a_backup_completed", **result)
        return result
    except BackupError as exc:
        code = str(exc)
        failed = _epoch()
        state.update(
            {
                "last_attempt_epoch": started,
                "last_attempt_success": False,
                "last_attempt_duration_seconds": failed - started,
                "last_failure_epoch": failed,
                "last_error": code,
            }
        )
        try:
            _save_state(state)
        except OSError:
            _print_event("t3a_backup_state_write_failed")
        _print_event("t3a_backup_failed", error=code)
        raise
    except OSError as exc:
        code = "os_error"
        failed = _epoch()
        state.update(
            {
                "last_attempt_epoch": started,
                "last_attempt_success": False,
                "last_attempt_duration_seconds": failed - started,
                "last_failure_epoch": failed,
                "last_error": code,
            }
        )
        try:
            _save_state(state)
        except OSError:
            _print_event("t3a_backup_state_write_failed")
        _print_event(
            "t3a_backup_failed",
            error=code,
            detail=_redact(str(exc), run_secrets),
        )
        raise BackupError(code) from exc
    finally:
        for path in files.values():
            try:
                if path.exists() and path.stat().st_size == 0:
                    path.unlink()
            except OSError:
                pass
        for path in (
            BACKUP_DIR / f".{files['dump'].name}.incomplete",
            BACKUP_DIR / f".{files['manifest'].name}.incomplete",
            BACKUP_DIR / f".{files['fingerprint'].name}.incomplete",
        ):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass
        shutil.rmtree(temp_dir, ignore_errors=True)


def _lock_backup() -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = STATE_DIR / ".backup.lock"
    handle = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def _unlock_backup(handle: int) -> None:
    try:
        fcntl.flock(handle, fcntl.LOCK_UN)
    finally:
        os.close(handle)


def _backup_once() -> int:
    handle = _lock_backup()
    try:
        _attempt_backup()
        return 0
    except BackupError:
        return 1
    finally:
        _unlock_backup(handle)


def _sleep_with_stop(seconds: float, stop: dict[str, bool]) -> None:
    deadline = time.monotonic() + seconds
    while not stop["requested"]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(0.5, remaining))


def _backup_loop() -> int:
    stop = {"requested": False}

    def request_stop(_signum: int, _frame: object) -> None:
        stop["requested"] = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    _print_event(
        "t3a_backup_scheduler_started",
        interval_seconds=BACKUP_INTERVAL_SECONDS,
        initial_delay_seconds=BACKUP_INITIAL_DELAY_SECONDS,
        retention=BACKUP_RETENTION,
    )
    _sleep_with_stop(BACKUP_INITIAL_DELAY_SECONDS, stop)
    while not stop["requested"]:
        try:
            _backup_once()
        except Exception as exc:  # keep scheduled backups alive after failures
            _print_event(
                "t3a_backup_scheduler_error",
                error=type(exc).__name__,
            )
        _sleep_with_stop(BACKUP_INTERVAL_SECONDS, stop)
    _print_event("t3a_backup_scheduler_stopped")
    return 0


def _restore(backup_id: str) -> int:
    if not re.fullmatch(r"[0-9A-Za-z]+", backup_id):
        raise BackupError("invalid_backup_id")
    files = _backup_files(backup_id)
    manifest = _read_json(files["manifest"])
    if manifest is None:
        raise BackupError("manifest_missing_or_invalid")
    if manifest.get("backup_id") != backup_id:
        raise BackupError("manifest_backup_id_mismatch")
    if manifest.get("encrypted_file") != files["dump"].name:
        raise BackupError("manifest_file_mismatch")
    if manifest.get("fingerprint_file") != files["fingerprint"].name:
        raise BackupError("manifest_file_mismatch")
    expected_encrypted_sha = manifest.get("ciphertext_sha256")
    expected_fingerprint_sha = manifest.get("fingerprint_sha256")
    expected_hmac = manifest.get("cipher_hmac_sha256")
    expected_plain_sha = manifest.get("plaintext_sha256")
    if not all(
        isinstance(value, str) and value
        for value in (
            expected_encrypted_sha,
            expected_fingerprint_sha,
            expected_hmac,
            expected_plain_sha,
        )
    ):
        raise BackupError("manifest_fields_missing")
    if _sha256_file(files["fingerprint"]) != expected_fingerprint_sha:
        raise BackupError("fingerprint_sha_mismatch")
    if _sha256_file(files["dump"]) != expected_encrypted_sha:
        raise BackupError("ciphertext_sha_mismatch")
    env = _connection_env(RESTORE_DATABASE_URL_FILE)
    database_name = env["PGDATABASE"]
    if not _restore_target_name_is_isolated(database_name):
        raise BackupError("restore_target_name_not_isolated")
    existing_tables = _scalar(
        env,
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema='public' AND table_type='BASE TABLE'",
    )
    if existing_tables != "0":
        raise BackupError("restore_target_not_empty")

    mac_key = _load_hex_key(MAC_KEY_FILE)
    started = _epoch()
    temp_dir = Path(tempfile.mkdtemp(prefix="t3a-restore-", dir="/tmp"))
    try:
        plaintext = temp_dir / "backup.dump"
        _decrypt_backup(
            files["dump"],
            plaintext,
            ENC_KEY_FILE,
            mac_key,
            expected_hmac,
        )
        if _sha256_file(plaintext) != expected_plain_sha:
            raise BackupError("plaintext_sha_mismatch")
        listing = _run(["pg_restore", "--list", str(plaintext)], env=env, check=False)
        if listing.returncode != 0 or "Archive" not in listing.stdout:
            raise BackupError("pg_restore_list_failed")
        restored = subprocess.run(
            [
                "pg_restore",
                "--no-owner",
                "--no-privileges",
                "--exit-on-error",
                f"--dbname={env['PGDATABASE']}",
                str(plaintext),
            ],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        if restored.returncode != 0:
            _print_event(
                "t3a_restore_command_failed",
                command="pg_restore",
                detail=_redact(restored.stderr, _secrets_for_redaction()),
            )
            raise BackupError(f"pg_restore_failed:{restored.returncode}")
        actual_rows, total_rows = _fingerprint_database(env)
        expected_lines = files["fingerprint"].read_text(encoding="utf-8").splitlines()
        if actual_rows != expected_lines:
            raise BackupError("restored_data_fingerprint_mismatch")
        restored_alembic = _scalar(env, "SELECT version_num FROM public.alembic_version LIMIT 1")
        if restored_alembic != manifest.get("alembic_version"):
            raise BackupError("restored_alembic_version_mismatch")
        completed = _epoch()
        report = {
            "event": "t3a_restore_completed",
            "backup_id": backup_id,
            "target_database": database_name,
            "restored_table_count": len(actual_rows),
            "restored_total_rows": total_rows,
            "alembic_version": restored_alembic,
            "fingerprint_match": True,
            "hmac_verified": True,
            "ciphertext_sha256_match": True,
            "plaintext_sha256_match": True,
            "duration_seconds": round(completed - started, 3),
        }
        print(json.dumps(report, ensure_ascii=False, separators=(",", ":")), flush=True)
        return 0
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _restore_target_name_is_isolated(database_name: str) -> bool:
    """Only fresh t3a_restore* databases may ever be restore targets."""
    return bool(re.fullmatch(r"t3a_restore(?:_[a-z0-9_]+)?", database_name))


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("backup-loop")
    subparsers.add_parser("backup-once")
    restore = subparsers.add_parser("restore")
    restore.add_argument("--backup-id", default=RESTORE_BACKUP_ID)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    command = args.command or "backup-loop"
    try:
        if command == "backup-loop":
            return _backup_loop()
        if command == "backup-once":
            return _backup_once()
        if command == "restore":
            if not args.backup_id:
                raise BackupError("restore_backup_id_required")
            return _restore(args.backup_id)
        raise BackupError("unsupported_command")
    except BackupError as exc:
        _print_event("t3a_tool_failed", command=command, error=str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
