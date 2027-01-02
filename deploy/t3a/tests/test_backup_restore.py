from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "backup" / "backup_restore.py"
spec = importlib.util.spec_from_file_location("t3a_backup_restore", MODULE_PATH)
assert spec and spec.loader
backup = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = backup
spec.loader.exec_module(backup)


def test_restore_target_must_be_new_isolated_database() -> None:
    assert backup._restore_target_name_is_isolated("t3a_restore")
    assert backup._restore_target_name_is_isolated("t3a_restore_day2")
    assert not backup._restore_target_name_is_isolated("t3a")
    assert not backup._restore_target_name_is_isolated("t3a_restore;drop")
    assert not backup._restore_target_name_is_isolated("postgres")
    assert not backup._restore_target_name_is_isolated("t3a_other")


def test_redaction_removes_passwords_and_url_credentials() -> None:
    text = "postgresql://t3a_app:supersecret@db:5432/t3a password=supersecret"
    redacted = backup._redact(text, ["supersecret"])
    assert "supersecret" not in redacted
    assert "<redacted>" in redacted


def test_invalid_or_missing_keys_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(backup.BackupError):
        backup._load_hex_key(str(tmp_path / "missing"))
    bad = tmp_path / "bad"
    bad.write_text("not-a-key", encoding="utf-8")
    with pytest.raises(backup.BackupError):
        backup._load_hex_key(str(bad))


def test_openssl_round_trip_and_hmac_rejection(tmp_path: Path) -> None:
    encryption_key = tmp_path / "enc.key"
    mac_key = tmp_path / "mac.key"
    encryption_key.write_text("aa" * 32, encoding="utf-8")
    mac_key.write_text("bb" * 32, encoding="utf-8")
    plaintext = tmp_path / "plain.dump"
    plaintext.write_bytes(b"synthetic data for encryption test\n")
    ciphertext = tmp_path / "cipher.enc"
    mac = backup._encrypt_backup(
        plaintext, ciphertext, str(encryption_key), bytes.fromhex("bb" * 32)
    )
    assert ciphertext.read_bytes() != plaintext.read_bytes()
    recovered = tmp_path / "recovered.dump"
    backup._decrypt_backup(
        ciphertext,
        recovered,
        str(encryption_key),
        bytes.fromhex("bb" * 32),
        mac,
    )
    assert recovered.read_bytes() == plaintext.read_bytes()
    with pytest.raises(backup.BackupError, match="ciphertext_hmac_mismatch"):
        backup._decrypt_backup(
            ciphertext,
            tmp_path / "wrong.dump",
            str(encryption_key),
            bytes.fromhex("bb" * 32),
            "0" * 64,
        )


def test_retention_keeps_newest_matching_backups_and_ignores_unknown_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backup, "BACKUP_DIR", tmp_path)
    monkeypatch.setattr(backup, "BACKUP_RETENTION", 2)
    ids = ["20270102T000001Z", "20270102T000002Z", "20270102T000003Z"]
    for backup_id in ids:
        for path in backup._backup_files(backup_id).values():
            path.write_text("synthetic", encoding="utf-8")
    unrelated = tmp_path / "not-a-t3a-backup.txt"
    unrelated.write_text("keep", encoding="utf-8")
    removed = backup._prune_backups()
    assert removed == 3
    assert not (tmp_path / "t3a_backup_20270102T000001Z.dump.enc").exists()
    assert (tmp_path / "t3a_backup_20270102T000002Z.dump.enc").exists()
    assert (tmp_path / "t3a_backup_20270102T000003Z.dump.enc").exists()
    assert unrelated.read_text(encoding="utf-8") == "keep"


def test_state_file_is_atomic_and_has_no_secret_material(tmp_path: Path) -> None:
    state_path = tmp_path / "backup-state.json"
    backup._write_json_atomic(state_path, {"last_attempt_success": True})
    parsed = json.loads(state_path.read_text(encoding="utf-8"))
    assert parsed == {"last_attempt_success": True}
    assert not list(tmp_path.glob(".*tmp*"))
