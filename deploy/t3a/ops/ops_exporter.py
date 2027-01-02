"""Dependency-free T3-A availability, backup and certificate exporter.

The exporter runs on the internal T3-A network. It does not mount the Docker
socket, execute user-supplied commands, write to the backup media, or expose a
public endpoint. Prometheus scrapes /metrics; Alertmanager posts to /alerts.
Received alerts are kept in memory and echoed as structured logs so the local
alert path can be verified without an external notification provider.
"""

from __future__ import annotations

import json
import os
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

API_READY_URL = os.environ.get("T3A_API_READY_URL", "http://api:8000/api/v1/health/ready")
DB_HOST = os.environ.get("T3A_DB_HOST", "db")
DB_PORT = int(os.environ.get("T3A_DB_PORT", "5432"))
EDGE_TLS_HOST = os.environ.get("T3A_EDGE_TLS_HOST", "edge")
EDGE_TLS_PORT = int(os.environ.get("T3A_EDGE_TLS_PORT", "10443"))
EDGE_SERVER_NAME = os.environ.get("T3A_EDGE_SERVER_NAME", "edge")
CA_FILE = os.environ.get("T3A_CA_FILE", "/run/secrets/tls_ca_cert")
BACKUP_STATE_FILE = os.environ.get(
    "T3A_BACKUP_STATE_FILE", "/var/lib/t3a/backup-state/backup-state.json"
)
DISK_PATH = os.environ.get("T3A_DISK_PATH", "/var/lib/t3a/backup-media")
PROBE_INTERVAL_SECONDS = float(os.environ.get("T3A_PROBE_INTERVAL_SECONDS", "5"))
PROBE_TIMEOUT_SECONDS = float(os.environ.get("T3A_PROBE_TIMEOUT_SECONDS", "3"))
LISTEN_PORT = int(os.environ.get("T3A_OPS_LISTEN_PORT", "9100"))
OPS_ROLE = os.environ.get("T3A_OPS_ROLE", "exporter")
MAX_ALERT_BYTES = 1024 * 1024
MAX_ALERTS_PER_DELIVERY = 200
MAX_RECENT_DELIVERIES = 50

PROBE_COMPONENTS = ("api-ready", "db-tcp", "edge-tls")


@dataclass(frozen=True)
class ProbeResult:
    component: str
    success: bool
    latency_seconds: float
    http_status: int | None = None
    certificate_expiry_epoch: float | None = None


class MetricsState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._probes: dict[str, ProbeResult] = {}
        self._backup: dict[str, Any] | None = None
        self._backup_available = False
        self._disk_probe_success = False
        self._disk_free_bytes: int | None = None
        self._disk_size_bytes: int | None = None
        self._last_probe_epoch: float | None = None
        self._deliveries: deque[dict[str, Any]] = deque(maxlen=MAX_RECENT_DELIVERIES)
        self._deliveries_total = 0

    @property
    def deliveries_total(self) -> int:
        with self._lock:
            return self._deliveries_total

    def update_probe(self, result: ProbeResult) -> None:
        with self._lock:
            self._probes[result.component] = result

    def update_backup(self, backup: dict[str, Any] | None, available: bool) -> None:
        with self._lock:
            self._backup = backup
            self._backup_available = available

    def update_disk(
        self, *, probe_success: bool, free_bytes: int | None, size_bytes: int | None
    ) -> None:
        with self._lock:
            self._disk_probe_success = probe_success
            self._disk_free_bytes = free_bytes
            self._disk_size_bytes = size_bytes

    def mark_probe_cycle(self, epoch: float) -> None:
        with self._lock:
            self._last_probe_epoch = epoch

    def add_delivery(self, delivery: dict[str, Any]) -> None:
        with self._lock:
            self._deliveries.append(delivery)
            self._deliveries_total += 1

    def recent_deliveries(self) -> dict[str, Any]:
        with self._lock:
            return {
                "total": self._deliveries_total,
                "deliveries": list(self._deliveries),
            }

    def update_disk_from_path(self, path: str) -> None:
        try:
            values = os.statvfs(path)
            free_bytes = values.f_bavail * values.f_frsize
            size_bytes = values.f_blocks * values.f_frsize
        except (OSError, ValueError):
            self.update_disk(probe_success=False, free_bytes=None, size_bytes=None)
            return
        self.update_disk(probe_success=True, free_bytes=free_bytes, size_bytes=size_bytes)

    def load_backup_state(self, path: str) -> None:
        try:
            raw = Path(path).read_text(encoding="utf-8")
            if len(raw) > 65536:
                raise ValueError("backup state is too large")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError("backup state is not an object")
        except (OSError, ValueError, json.JSONDecodeError):
            self.update_backup(None, False)
            return
        self.update_backup(parsed, True)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "probes": dict(self._probes),
                "backup": self._backup,
                "backup_available": self._backup_available,
                "disk_probe_success": self._disk_probe_success,
                "disk_free_bytes": self._disk_free_bytes,
                "disk_size_bytes": self._disk_size_bytes,
                "last_probe_epoch": self._last_probe_epoch,
                "deliveries_total": self._deliveries_total,
            }


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def _sample(
    name: str,
    value: int | float | bool,
    labels: dict[str, str] | None = None,
) -> str:
    rendered = str(int(value)) if isinstance(value, bool) else repr(value)
    if labels:
        label_text = ",".join(
            f'{key}="{_escape_label(value_text)}"' for key, value_text in sorted(labels.items())
        )
        return f"{name}{{{label_text}}} {rendered}"
    return f"{name} {rendered}"


def _metric_block(name: str, help_text: str, metric_type: str, samples: list[str]) -> list[str]:
    return [
        f"# HELP {name} {help_text}",
        f"# TYPE {name} {metric_type}",
        *samples,
    ]


def render_metrics(snapshot: dict[str, Any]) -> str:
    lines: list[str] = []
    probes: dict[str, ProbeResult] = snapshot["probes"]

    success_samples: list[str] = []
    latency_samples: list[str] = []
    status_samples: list[str] = []
    expiry_samples: list[str] = []
    days_samples: list[str] = []
    for component in PROBE_COMPONENTS:
        result = probes.get(component)
        if result is None:
            continue
        labels = {"component": component}
        success_samples.append(_sample("t3a_probe_success", result.success, labels))
        latency_samples.append(_sample("t3a_probe_latency_seconds", result.latency_seconds, labels))
        if result.http_status is not None:
            status_samples.append(_sample("t3a_probe_http_status", result.http_status, labels))
        if result.certificate_expiry_epoch is not None:
            expiry_samples.append(
                _sample(
                    "t3a_certificate_expiry_timestamp_seconds",
                    result.certificate_expiry_epoch,
                    labels,
                )
            )
            days_samples.append(
                _sample(
                    "t3a_certificate_days_remaining",
                    max(0.0, (result.certificate_expiry_epoch - time.time()) / 86400),
                    labels,
                )
            )
    lines += _metric_block(
        "t3a_probe_success",
        "Probe success (1=up, 0=down) for T3-A components.",
        "gauge",
        success_samples,
    )
    lines += _metric_block(
        "t3a_probe_latency_seconds",
        "Probe latency in seconds.",
        "gauge",
        latency_samples,
    )
    if status_samples:
        lines += _metric_block(
            "t3a_probe_http_status",
            "Last HTTP or TLS-probe HTTP status code.",
            "gauge",
            status_samples,
        )
    if expiry_samples:
        lines += _metric_block(
            "t3a_certificate_expiry_timestamp_seconds",
            "Edge TLS leaf certificate notAfter as Unix time.",
            "gauge",
            expiry_samples,
        )
        lines += _metric_block(
            "t3a_certificate_days_remaining",
            "Days until the Edge TLS leaf certificate expires.",
            "gauge",
            days_samples,
        )

    backup = snapshot["backup"]
    backup_available = snapshot["backup_available"]
    lines += _metric_block(
        "t3a_backup_state_available",
        "Whether backup state was readable (1=yes, 0=no).",
        "gauge",
        [_sample("t3a_backup_state_available", backup_available)],
    )
    if isinstance(backup, dict):
        for key, metric_name, metric_help in (
            (
                "last_attempt_epoch",
                "t3a_backup_last_attempt_timestamp_seconds",
                "Last backup attempt Unix timestamp.",
            ),
            (
                "last_success_epoch",
                "t3a_backup_last_success_timestamp_seconds",
                "Last successful backup Unix timestamp.",
            ),
            (
                "last_failure_epoch",
                "t3a_backup_last_failure_timestamp_seconds",
                "Last failed backup Unix timestamp.",
            ),
            (
                "ciphertext_bytes",
                "t3a_backup_ciphertext_bytes",
                "Size of the latest encrypted backup.",
            ),
        ):
            value = backup.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                lines += _metric_block(
                    metric_name,
                    metric_help,
                    "gauge",
                    [_sample(metric_name, value)],
                )
        if isinstance(backup.get("last_attempt_success"), bool):
            lines += _metric_block(
                "t3a_backup_last_attempt_success",
                "Last backup attempt succeeded.",
                "gauge",
                [_sample("t3a_backup_last_attempt_success", backup["last_attempt_success"])],
            )

    disk_probe = snapshot["disk_probe_success"]
    free_bytes = snapshot["disk_free_bytes"]
    size_bytes = snapshot["disk_size_bytes"]
    lines += _metric_block(
        "t3a_disk_probe_success",
        "Whether the backup-media filesystem probe succeeded.",
        "gauge",
        [_sample("t3a_disk_probe_success", disk_probe)],
    )
    if disk_probe and free_bytes is not None and size_bytes is not None:
        lines += _metric_block(
            "t3a_disk_free_bytes",
            "Free bytes on the dedicated backup media filesystem.",
            "gauge",
            [
                _sample(
                    "t3a_disk_free_bytes",
                    free_bytes,
                    {"mount": "/var/lib/t3a/backup-media"},
                )
            ],
        )
        lines += _metric_block(
            "t3a_disk_size_bytes",
            "Total bytes on the dedicated backup media filesystem.",
            "gauge",
            [
                _sample(
                    "t3a_disk_size_bytes",
                    size_bytes,
                    {"mount": "/var/lib/t3a/backup-media"},
                )
            ],
        )

    last_probe = snapshot["last_probe_epoch"]
    if last_probe is not None:
        lines += _metric_block(
            "t3a_last_probe_timestamp_seconds",
            "Unix timestamp of the last complete exporter probe cycle.",
            "gauge",
            [_sample("t3a_last_probe_timestamp_seconds", last_probe)],
        )
    lines += _metric_block(
        "t3a_alert_sink_received_total",
        "Alertmanager webhook deliveries received by the local alert sink.",
        "counter",
        [_sample("t3a_alert_sink_received_total", snapshot["deliveries_total"])],
    )
    return "\n".join(lines) + "\n"


def _probe_api_ready() -> ProbeResult:
    started = time.monotonic()
    status: int | None = None
    try:
        with urllib.request.urlopen(API_READY_URL, timeout=PROBE_TIMEOUT_SECONDS) as response:
            status = int(response.status)
        success = status == 200
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        success = False
    except (OSError, urllib.error.URLError):
        success = False
    return ProbeResult(
        component="api-ready",
        success=success,
        latency_seconds=time.monotonic() - started,
        http_status=status,
    )


def _probe_db_tcp() -> ProbeResult:
    started = time.monotonic()
    success = False
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=PROBE_TIMEOUT_SECONDS):
            success = True
    except OSError:
        success = False
    return ProbeResult(
        component="db-tcp",
        success=success,
        latency_seconds=time.monotonic() - started,
    )


def _probe_edge_tls() -> ProbeResult:
    started = time.monotonic()
    status: int | None = None
    expiry_epoch: float | None = None
    success = False
    try:
        context = ssl.create_default_context(cafile=CA_FILE)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        with socket.create_connection(
            (EDGE_TLS_HOST, EDGE_TLS_PORT), timeout=PROBE_TIMEOUT_SECONDS
        ) as raw_socket:
            with context.wrap_socket(raw_socket, server_hostname=EDGE_SERVER_NAME) as tls_socket:
                peer = tls_socket.getpeercert()
                if isinstance(peer, dict) and peer.get("notAfter"):
                    expiry_epoch = float(ssl.cert_time_to_seconds(peer["notAfter"]))
                tls_socket.sendall(
                    b"GET /healthz HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
                )
                response = bytearray()
                while len(response) < 4096:
                    chunk = tls_socket.recv(1024)
                    if not chunk:
                        break
                    response.extend(chunk)
                    if b"\r\n\r\n" in response:
                        break
                first_line = bytes(response).split(b"\r\n", 1)[0].decode("ascii", "replace")
                status = int(first_line.split()[1])
                success = status == 200
    except (OSError, ssl.SSLError, ValueError, IndexError):
        success = False
    return ProbeResult(
        component="edge-tls",
        success=success,
        latency_seconds=time.monotonic() - started,
        http_status=status,
        certificate_expiry_epoch=expiry_epoch,
    )


def parse_alertmanager_payload(raw: bytes) -> dict[str, Any]:
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    alerts = payload.get("alerts")
    if not isinstance(alerts, list):
        raise ValueError("payload.alerts must be an array")
    if len(alerts) > MAX_ALERTS_PER_DELIVERY:
        raise ValueError("too many alerts in one delivery")
    recorded: list[dict[str, Any]] = []
    for alert in alerts:
        if not isinstance(alert, dict):
            raise ValueError("each alert must be an object")
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})
        if not isinstance(labels, dict) or not isinstance(annotations, dict):
            raise ValueError("alert labels and annotations must be objects")
        recorded.append(
            {
                "status": str(alert.get("status", ""))[:32],
                "labels": {
                    str(key)[:128]: str(value)[:512] for key, value in list(labels.items())[:64]
                },
                "annotations": {
                    key: str(value)[:1024]
                    for key, value in annotations.items()
                    if key in {"summary", "description", "runbook_url"}
                },
                "starts_at": str(alert.get("startsAt", ""))[:64],
                "ends_at": str(alert.get("endsAt", ""))[:64],
            }
        )
    return {
        "received_at_epoch": time.time(),
        "status": str(payload.get("status", ""))[:32],
        "receiver": str(payload.get("receiver", ""))[:128],
        "alerts": recorded,
    }


def _download_state(state: MetricsState, path: str) -> None:
    state.load_backup_state(path)
    state.update_disk_from_path(DISK_PATH)


def _probe_loop(state: MetricsState, stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        for probe in (_probe_api_ready, _probe_db_tcp, _probe_edge_tls):
            state.update_probe(probe())
        _download_state(state, BACKUP_STATE_FILE)
        state.mark_probe_cycle(time.time())
        print(
            json.dumps(
                {
                    "event": "t3a_probe_cycle",
                    "timestamp_epoch": time.time(),
                },
                separators=(",", ":"),
            ),
            flush=True,
        )
        stop_event.wait(max(1.0, PROBE_INTERVAL_SECONDS))


class OpsRequestHandler(BaseHTTPRequestHandler):
    state: MetricsState
    role: str = "exporter"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        # Keep the exporter logs structured and avoid per-scrape access noise.
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - HTTP handler API
        path = urlsplit(self.path).path
        if path == "/metrics":
            if self.role != "exporter":
                self._send(404, b'{"detail":"not found"}\n', "application/json")
                return
            body = render_metrics(self.state.snapshot()).encode("utf-8")
            self._send(200, body, "text/plain; version=0.0.4; charset=utf-8")
            return
        if path in {"/healthz", "/ready"}:
            self._send(200, b'{"status":"ok"}\n', "application/json")
            return
        if path == "/alerts":
            if self.role != "alert-sink":
                self._send(404, b'{"detail":"not found"}\n', "application/json")
                return
            body = json.dumps(
                self.state.recent_deliveries(), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            self._send(200, body, "application/json")
            return
        self._send(404, b'{"detail":"not found"}\n', "application/json")

    def do_POST(self) -> None:  # noqa: N802 - HTTP handler API
        path = urlsplit(self.path).path
        if self.role != "alert-sink":
            self._send(404, b'{"detail":"not found"}\n', "application/json")
            return
        if path != "/alerts":
            self._send(404, b'{"detail":"not found"}\n', "application/json")
            return
        try:
            content_length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send(411, b'{"detail":"content-length required"}\n', "application/json")
            return
        if content_length < 0 or content_length > MAX_ALERT_BYTES:
            self._send(413, b'{"detail":"payload too large"}\n', "application/json")
            return
        raw = self.rfile.read(content_length)
        try:
            delivery = parse_alertmanager_payload(raw)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            self._send(400, b'{"detail":"invalid alertmanager payload"}\n', "application/json")
            return
        self.state.add_delivery(delivery)
        print(
            json.dumps(
                {
                    "event": "t3a_alert_delivered",
                    "total": self.state.deliveries_total,
                    "status": delivery["status"],
                    "receiver": delivery["receiver"],
                    "alerts": [
                        {
                            "status": alert["status"],
                            "labels": alert["labels"],
                        }
                        for alert in delivery["alerts"]
                    ],
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            flush=True,
        )
        self._send(
            200,
            json.dumps(
                {"status": "recorded", "alerts": len(delivery["alerts"])},
                separators=(",", ":"),
            ).encode("utf-8"),
            "application/json",
        )


class OpsHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    state = MetricsState()
    if OPS_ROLE == "alert-sink":
        OpsRequestHandler.state = state
        OpsRequestHandler.role = "alert-sink"
        server = OpsHTTPServer(("0.0.0.0", LISTEN_PORT), OpsRequestHandler)
        print(
            json.dumps(
                {
                    "event": "t3a_alert_sink_started",
                    "listen_port": LISTEN_PORT,
                },
                separators=(",", ":"),
            ),
            flush=True,
        )
        try:
            server.serve_forever()
        finally:
            server.server_close()
        return

    stop_event = threading.Event()
    _download_state(state, BACKUP_STATE_FILE)
    for probe in (_probe_api_ready, _probe_db_tcp, _probe_edge_tls):
        state.update_probe(probe())
    state.mark_probe_cycle(time.time())
    thread = threading.Thread(
        target=_probe_loop, args=(state, stop_event), daemon=True, name="t3a-probes"
    )
    thread.start()
    OpsRequestHandler.state = state
    OpsRequestHandler.role = "exporter"
    server = OpsHTTPServer(("0.0.0.0", LISTEN_PORT), OpsRequestHandler)
    print(
        json.dumps(
            {
                "event": "t3a_ops_exporter_started",
                "listen_port": LISTEN_PORT,
                "probe_interval_seconds": PROBE_INTERVAL_SECONDS,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )
    try:
        server.serve_forever()
    finally:
        stop_event.set()
        server.server_close()


if __name__ == "__main__":
    main()
