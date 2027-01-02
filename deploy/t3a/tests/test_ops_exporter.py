from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "ops" / "ops_exporter.py"
spec = importlib.util.spec_from_file_location("t3a_ops_exporter", MODULE_PATH)
assert spec and spec.loader
ops = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ops
spec.loader.exec_module(ops)


def test_alertmanager_payload_records_labels_and_only_safe_annotations() -> None:
    payload = {
        "version": "4",
        "status": "firing",
        "receiver": "local-webhook",
        "alerts": [
            {
                "status": "firing",
                "labels": {"alertname": "T3AApiNotReady", "component": "api"},
                "annotations": {
                    "summary": "API down",
                    "description": "readiness failed",
                    "runbook_url": "docs/runbook#api",
                    "secret_note": "must not be recorded",
                },
                "startsAt": "2027-01-02T00:00:00Z",
                "endsAt": "0001-01-01T00:00:00Z",
            }
        ],
    }
    parsed = ops.parse_alertmanager_payload(json.dumps(payload).encode("utf-8"))
    assert parsed["status"] == "firing"
    assert parsed["alerts"][0]["labels"]["component"] == "api"
    assert parsed["alerts"][0]["annotations"]["summary"] == "API down"
    assert "secret_note" not in parsed["alerts"][0]["annotations"]


@pytest.mark.parametrize(
    "payload",
    [
        b"not json",
        b"[]",
        b'{"alerts": "not-a-list"}',
        b'{"alerts": [{"labels": "not-an-object"}]}',
        b'{"alerts": [{"labels": {}, "annotations": []}]}',
    ],
)
def test_alertmanager_payload_rejects_invalid_shapes(payload: bytes) -> None:
    with pytest.raises((ValueError, UnicodeDecodeError, json.JSONDecodeError)):
        ops.parse_alertmanager_payload(payload)


def test_metric_labels_are_escaped() -> None:
    assert ops._escape_label('a"b\\c\nd') == 'a\\"b\\\\c\\nd'
    sample = ops._sample("x_metric", 1, {"label": 'a"b'})
    assert sample == 'x_metric{label="a\\"b"} 1'


def _snapshot() -> dict[str, object]:
    return {
        "probes": {
            "api-ready": ops.ProbeResult("api-ready", True, 0.01, http_status=200),
            "db-tcp": ops.ProbeResult("db-tcp", True, 0.002),
            "edge-tls": ops.ProbeResult(
                "edge-tls",
                True,
                0.02,
                http_status=200,
                certificate_expiry_epoch=1800000000.0,
            ),
        },
        "backup": {
            "last_attempt_success": True,
            "last_attempt_epoch": 1760000000.5,
            "last_success_epoch": 1760000000.5,
            "last_failure_epoch": 1759999999.0,
            "ciphertext_bytes": 1234,
        },
        "backup_available": True,
        "disk_probe_success": True,
        "disk_free_bytes": 10_000,
        "disk_size_bytes": 100_000,
        "last_probe_epoch": 1760000001.0,
        "deliveries_total": 2,
    }


def test_metrics_are_well_formed_and_do_not_duplicate_sample_series() -> None:
    text = ops.render_metrics(_snapshot())
    names = []
    samples = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})? (\S+)", line)
        assert match, line
        names.append(match.group(1))
        samples.append((match.group(1), match.group(2) or ""))
    assert len(samples) == len(set(samples))
    assert names.count("t3a_backup_last_success_timestamp_seconds") == 1
    assert names.count("t3a_disk_free_bytes") == 1
    assert 't3a_probe_success{component="api-ready"} 1' in text
    assert 't3a_disk_free_bytes{mount="/var/lib/t3a/backup-media"} 10000' in text


def test_missing_backup_state_keeps_no_stale_backup_samples() -> None:
    snapshot = _snapshot()
    snapshot["backup"] = None
    snapshot["backup_available"] = False
    text = ops.render_metrics(snapshot)
    assert "t3a_backup_state_available 0" in text
    assert "t3a_backup_last_success_timestamp_seconds" not in text
    assert "t3a_backup_ciphertext_bytes" not in text


def test_failed_disk_probe_does_not_emit_disk_free_sample() -> None:
    snapshot = _snapshot()
    snapshot["disk_probe_success"] = False
    text = ops.render_metrics(snapshot)
    assert "t3a_disk_probe_success 0" in text
    assert "t3a_disk_free_bytes" not in text
