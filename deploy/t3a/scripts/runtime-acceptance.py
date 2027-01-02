#!/usr/bin/env python3
"""Repeatable live acceptance tests for the isolated T3-A stack.

This script only uses the T3-A Compose project and loopback Edge endpoint. The
existing 8000 API and 55433 database are inspected read-only only to verify
that they were not changed. It never prints or records a credential or JWT.
"""

from __future__ import annotations

import concurrent.futures
import http.client
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE = REPO_ROOT / "deploy" / "t3a" / "scripts" / "compose.sh"
RUNTIME = Path(os.environ.get("T3A_RUNTIME_DIR", str(Path.home() / "AIC001-T3A-Runtime-20270102")))
CA_FILE = RUNTIME / "secrets" / "tls_ca_cert"
FOUNDER_PASSWORD_FILE = RUNTIME / "secrets" / "synthetic_founder_password"
BACKUP_DIR = RUNTIME / "backups"
EDGE_BASE = "https://127.0.0.1:8443"
FOUNDER_EMAIL = "t3a-founder@example.com"
SYNTHETIC_PREFIX = "[T3A-SYNTHETIC]"
SECRET_SCAN_EXCLUDED = {
    "tls_ca_cert",
    "tls_edge_cert",
    "tls_edge_fullchain",
    "tls_ca.srl",
}
ENV = os.environ.copy()
ENV["T3A_RUNTIME_DIR"] = str(RUNTIME)
SSL_CONTEXT = ssl.create_default_context(cafile=str(CA_FILE))
SSL_CONTEXT.minimum_version = ssl.TLSVersion.TLSv1_2


class AcceptanceFailure(RuntimeError):
    pass


class HttpResult:
    def __init__(self, status: int, headers: dict[str, str], body: bytes) -> None:
        self.status = status
        self.headers = headers
        self.body = body

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8"))

    def text(self) -> str:
        return self.body.decode("utf-8", "replace")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AcceptanceFailure(message)


def run(
    args: list[str],
    *,
    check: bool = True,
    timeout: int = 120,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        args,
        env=ENV,
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if check and completed.returncode != 0:
        raise AcceptanceFailure(f"command failed ({completed.returncode}): {Path(args[0]).name}")
    return completed


def compose(*args: str, check: bool = True, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return run([str(COMPOSE), *args], check=check, timeout=timeout)


def docker(*args: str, check: bool = True, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return run(["docker", *args], check=check, timeout=timeout)


def wait_for(
    description: str,
    predicate: Callable[[], bool],
    *,
    timeout: float = 90,
    interval: float = 2,
) -> None:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception as exc:  # retry transient API/DNS/container transitions
            last_error = exc
        time.sleep(interval)
    message = f"timed out waiting for {description}"
    if last_error is not None:
        message += f" (last error: {type(last_error).__name__})"
    raise AcceptanceFailure(message)


def https_request(
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    token: str | None = None,
    timeout: int = 15,
) -> HttpResult:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(EDGE_BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, context=SSL_CONTEXT, timeout=timeout) as response:
            return HttpResult(
                int(response.status),
                {key.lower(): value for key, value in response.headers.items()},
                response.read(),
            )
    except urllib.error.HTTPError as exc:
        return HttpResult(
            int(exc.code),
            {key.lower(): value for key, value in exc.headers.items()},
            exc.read(),
        )


def http_redirect() -> tuple[int, dict[str, str]]:
    connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=10)
    connection.request("GET", "/")
    response = connection.getresponse()
    headers = {key.lower(): value for key, value in response.getheaders()}
    status = response.status
    response.read()
    connection.close()
    return status, headers


def internal_get_text(url: str) -> str:
    code = (
        f"import urllib.request; print(urllib.request.urlopen({url!r}, timeout=5).read().decode())"
    )
    return compose("exec", "-T", "alert-sink", "python", "-c", code).stdout


def internal_get_json(url: str) -> Any:
    return json.loads(internal_get_text(url).strip())


def active_alerts() -> list[dict[str, Any]]:
    return internal_get_json(
        "http://alertmanager:9093/api/v2/alerts"
        "?active=true&silenced=false&inhibited=false&unprocessed=false"
    )


def active_alert_names() -> list[str]:
    return sorted(str(alert.get("labels", {}).get("alertname", "")) for alert in active_alerts())


def sink_deliveries() -> list[dict[str, Any]]:
    return internal_get_json("http://127.0.0.1:9100/alerts")["deliveries"]


def wait_for_active_alert(name: str, *, present: bool, timeout: float = 120) -> None:
    wait_for(
        f"active alert {name} present={present}",
        lambda: (name in active_alert_names()) is present,
        timeout=timeout,
    )


def wait_for_delivery(name: str, status: str, timeout: float = 120) -> None:
    def delivered() -> bool:
        for delivery in sink_deliveries():
            if delivery.get("status") != status:
                continue
            for alert in delivery.get("alerts", []):
                if (
                    alert.get("labels", {}).get("alertname") == name
                    and alert.get("status") == status
                ):
                    return True
        return False

    wait_for(f"{name} {status} delivery to local alert sink", delivered, timeout=timeout)


def wait_no_active_alerts(timeout: float = 180) -> None:
    wait_for("all alerts to resolve", lambda: not active_alerts(), timeout=timeout)


def health_ready() -> HttpResult:
    return https_request("/api/v1/health/ready")


def wait_api_ready(timeout: float = 120) -> None:
    wait_for(
        "T3-A API readiness",
        lambda: health_ready().status == 200,
        timeout=timeout,
    )


def metrics_text() -> str:
    return internal_get_text("http://ops-exporter:9100/metrics")


def metric_value(text: str, metric: str, labels: str = "") -> float:
    prefix = metric + (f"{{{labels}}}" if labels else "")
    values = []
    for line in text.splitlines():
        if line.startswith(prefix + " "):
            values.append(float(line.rsplit(" ", 1)[1]))
    require(values, f"metric not found: {metric} {labels}")
    return values[-1]


def protected_snapshot() -> dict[str, Any]:
    api_pid = run(["lsof", "-nP", "-iTCP:8000", "-sTCP:LISTEN", "-t"], check=False).stdout.strip()
    db_proxy_pid = run(
        ["lsof", "-nP", "-iTCP:55433", "-sTCP:LISTEN", "-t"], check=False
    ).stdout.strip()
    health = run(
        [
            "curl",
            "-sS",
            "--max-time",
            "5",
            "-o",
            "/dev/null",
            "-w",
            "%{http_code}",
            "http://127.0.0.1:8000/api/v1/health",
        ],
        check=False,
    ).stdout.strip()
    db_state = docker(
        "inspect", "--format", "{{.State.Status}}", "aic001-minimal-db-1", check=False
    ).stdout.strip()
    return {
        "api_pid": api_pid,
        "api_health_http": health,
        "db_proxy_pid": db_proxy_pid,
        "db_container_status": db_state,
    }


def scan_for_secret_leaks(text: str) -> list[str]:
    leaked: list[str] = []
    for path in sorted((RUNTIME / "secrets").iterdir()):
        if path.name in SECRET_SCAN_EXCLUDED or not path.is_file():
            continue
        value = path.read_text(encoding="utf-8", errors="ignore").strip()
        if len(value) >= 16 and value in text:
            leaked.append(path.name)
    return leaked


def wait_run_to_exit(name: str, timeout: float = 120) -> None:
    wait_for(
        f"container {name} to exit",
        lambda: docker("inspect", "--format", "{{.State.Running}}", name).stdout.strip() == "false",
        timeout=timeout,
    )


def test_edge_tls_and_frontend() -> dict[str, Any]:
    root = https_request("/")
    require(root.status == 200, f"Edge root returned {root.status}")
    require("text/html" in root.headers.get("content-type", ""), "root is not HTML")
    required_headers = {
        "content-security-policy",
        "strict-transport-security",
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
        "permissions-policy",
    }
    missing = sorted(header for header in required_headers if header not in root.headers)
    require(not missing, f"missing security headers: {missing}")
    html = root.text()
    assets = sorted(set(re.findall(r'"(/assets/[^"]+\.(?:js|css))"', html)))
    require(assets, "no built frontend assets referenced by index.html")
    asset_statuses = {}
    for asset in assets[:3]:
        result = https_request(asset)
        asset_statuses[asset] = result.status
        require(result.status == 200, f"asset {asset} returned {result.status}")
    redirect_status, redirect_headers = http_redirect()
    require(redirect_status == 308, f"HTTP redirect returned {redirect_status}")
    require(
        redirect_headers.get("location") == "https://127.0.0.1:8443/",
        "HTTP redirect location is not the loopback HTTPS origin",
    )
    server_header = root.headers.get("server", "")
    require(not re.search(r"\d", server_header), "Edge Server header leaks version")
    return {
        "https_status": root.status,
        "tls_verified_with_t3a_ca": True,
        "security_headers": {key: root.headers[key] for key in sorted(required_headers)},
        "frontend_assets_checked": asset_statuses,
        "http_redirect_status": redirect_status,
        "http_redirect_location": redirect_headers.get("location"),
    }


def test_api_health_environment() -> dict[str, Any]:
    health = https_request("/api/v1/health")
    live = https_request("/api/v1/health/live")
    ready = health_ready()
    require(health.status == 200, "health is not 200")
    require(live.status == 200, "live is not 200")
    require(ready.status == 200, "ready is not 200")
    health_body = health.json()
    live_body = live.json()
    ready_body = ready.json()
    require(health_body.get("environment") == "staging", "API is not labelled staging")
    require(health_body.get("database") == "ok", "API reports database not ok")
    require(live_body.get("status") == "alive", "live response is not alive")
    require(ready_body.get("status") == "ready", "ready response is not ready")
    require(ready_body.get("worker_required") is False, "worker unexpectedly required")
    return {
        "health": health_body,
        "live_status": live_body.get("status"),
        "ready_status": ready_body.get("status"),
        "worker_required": ready_body.get("worker_required"),
    }


def test_docs_and_ops_not_exposed() -> dict[str, Any]:
    results = {}
    for path in ("/docs", "/docs/", "/redoc", "/openapi.json"):
        result = https_request(path)
        require(result.status == 404, f"{path} returned {result.status}")
        results[path] = result.status
    for path in ("/metrics", "/logs"):
        result = https_request(path)
        require(
            "text/html" in result.headers.get("content-type", ""),
            f"{path} is not the SPA fallback; an ops endpoint may be exposed",
        )
        results[path] = {
            "status": result.status,
            "content_type": result.headers.get("content-type"),
        }
    return results


def synthetic_login() -> str:
    password = FOUNDER_PASSWORD_FILE.read_text(encoding="utf-8").strip()
    login = https_request(
        "/api/v1/auth/login",
        method="POST",
        payload={"email": FOUNDER_EMAIL, "password": password},
    )
    require(login.status == 200, f"synthetic founder login returned {login.status}")
    body = login.json()
    token = body.get("access_token")
    require(isinstance(token, str) and token, "login did not return a token")
    return token


def test_synthetic_auth_and_data() -> dict[str, Any]:
    token = synthetic_login()
    me = https_request("/api/v1/auth/me", token=token)
    require(me.status == 200, f"auth/me returned {me.status}")
    require(me.json().get("role") == "founder", "synthetic user is not founder")
    tasks = https_request("/api/v1/tasks?limit=100", token=token)
    docs = https_request("/api/v1/knowledge/docs?limit=100", token=token)
    require(tasks.status == 200, "task list failed")
    require(docs.status == 200, "knowledge list failed")
    task_items = tasks.json().get("items", [])
    doc_items = docs.json().get("items", [])
    synthetic_tasks = [
        item for item in task_items if str(item.get("title", "")).startswith(SYNTHETIC_PREFIX)
    ]
    synthetic_docs = [
        item for item in doc_items if str(item.get("title", "")).startswith(SYNTHETIC_PREFIX)
    ]
    require(len(synthetic_tasks) >= 3, "expected at least 3 synthetic tasks")
    require(len(synthetic_docs) >= 3, "expected at least 3 synthetic knowledge docs")
    approvals = https_request("/api/v1/approvals", token=token)
    require(approvals.status == 503, "T2 approval API is not disabled")
    approval_detail = approvals.json().get("detail", {})
    require(
        isinstance(approval_detail, dict)
        and approval_detail.get("code") == "approval_api_disabled",
        "T2 approval API did not return the expected disabled error",
    )
    return {
        "synthetic_founder_email": FOUNDER_EMAIL,
        "synthetic_task_count": len(synthetic_tasks),
        "synthetic_knowledge_doc_count": len(synthetic_docs),
        "t2_approval_api_disabled_status": approvals.status,
        "t2_approval_api_detail_code": approval_detail.get("code"),
    }


def test_rate_limit() -> dict[str, Any]:
    require(https_request("/api/v1/health").status == 200, "health failed before rate test")

    def one_request(_: int) -> int:
        try:
            return https_request("/api/v1/t3a-rate-limit-probe", timeout=10).status
        except Exception:
            return 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        statuses = list(executor.map(one_request, range(100)))
    counts: dict[str, int] = {}
    for status in statuses:
        counts[str(status)] = counts.get(str(status), 0) + 1
    require(counts.get("429", 0) > 0, f"rate limiting did not return 429: {counts}")
    time.sleep(3)
    require(https_request("/api/v1/health").status == 200, "health failed after rate test")
    return {"requests": len(statuses), "status_counts": counts, "recovered": True}


def test_backup_once() -> dict[str, Any]:
    completed = compose(
        "exec", "-T", "backup", "python3", "/opt/t3a/backup_restore.py", "backup-once"
    )
    reports = []
    for line in completed.stdout.splitlines():
        if line.startswith("{"):
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict) and item.get("event") == "t3a_backup_completed":
                reports.append(item)
    require(len(reports) == 1, "backup-once did not emit a completion event")
    report = reports[0]
    backup_id = report["backup_id"]
    ciphertext = BACKUP_DIR / f"t3a_backup_{backup_id}.dump.enc"
    manifest_path = BACKUP_DIR / f"t3a_backup_{backup_id}.manifest.json"
    fingerprint_path = BACKUP_DIR / f"t3a_backup_{backup_id}.data-fingerprint.tsv"
    require(ciphertext.is_file(), "encrypted backup file is missing")
    require(manifest_path.is_file(), "backup manifest is missing")
    require(fingerprint_path.is_file(), "backup fingerprint file is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("backup_id") == backup_id, "manifest backup id mismatch")
    require(manifest.get("table_count") == 38, "backup table count is not 38")
    require(
        manifest.get("backup_self_check") == "passed_decrypt_and_pg_restore_list",
        "backup self-check not recorded",
    )
    plaintext_sample = (
        "This synthetic document verifies that knowledge content survives "
        "encrypted backup and restore."
    )
    require(
        plaintext_sample.encode() not in ciphertext.read_bytes(),
        "ciphertext contains plaintext sample",
    )
    require(not ciphertext.read_bytes()[:5] == b"PGDMP", "backup is not encrypted")
    return {
        "backup_id": backup_id,
        "table_count": manifest.get("table_count"),
        "total_rows": manifest.get("total_rows"),
        "alembic_version": manifest.get("alembic_version"),
        "ciphertext_bytes": manifest.get("ciphertext_bytes"),
        "backup_self_check": manifest.get("backup_self_check"),
        "synthetic_plaintext_not_in_ciphertext": True,
    }


def test_monitoring_baseline() -> dict[str, Any]:
    metrics = metrics_text()
    probes = {
        component: metric_value(metrics, "t3a_probe_success", f'component="{component}"')
        for component in ("api-ready", "db-tcp", "edge-tls")
    }
    require(all(value == 1 for value in probes.values()), f"probe failure: {probes}")
    require(metric_value(metrics, "t3a_backup_state_available") == 1, "backup state unavailable")
    require(
        metric_value(metrics, "t3a_backup_last_attempt_success") == 1,
        "latest backup state is not success",
    )
    require(metric_value(metrics, "t3a_disk_probe_success") == 1, "disk probe failed")
    days = metric_value(metrics, "t3a_certificate_days_remaining", 'component="edge-tls"')
    require(days > 14, f"certificate expiry is within 14 days: {days}")

    targets = internal_get_json("http://prometheus:9090/api/v1/targets")
    active_targets = targets.get("data", {}).get("activeTargets", [])
    t3a_targets = [
        target for target in active_targets if target.get("labels", {}).get("job") == "t3a-exporter"
    ]
    require(len(t3a_targets) == 1, "Prometheus has no single t3a-exporter target")
    require(t3a_targets[0].get("health") == "up", "Prometheus target is not up")
    alertmanager_ready = internal_get_text("http://alertmanager:9093/-/ready").strip()
    require(alertmanager_ready == "OK", "Alertmanager is not ready")

    checks = {}
    for label, args in (
        ("nginx_config", ("exec", "-T", "-u", "nginx", "edge", "nginx", "-t")),
        (
            "prometheus_config",
            (
                "exec",
                "-T",
                "prometheus",
                "promtool",
                "check",
                "config",
                "/etc/prometheus/prometheus.yml",
            ),
        ),
        (
            "prometheus_rules",
            (
                "exec",
                "-T",
                "prometheus",
                "promtool",
                "check",
                "rules",
                "/etc/prometheus/alert-rules.yml",
            ),
        ),
        (
            "prometheus_rule_tests",
            (
                "exec",
                "-T",
                "prometheus",
                "promtool",
                "test",
                "rules",
                "/etc/prometheus/alert-rules.test.yml",
            ),
        ),
        (
            "alertmanager_config",
            (
                "exec",
                "-T",
                "alertmanager",
                "amtool",
                "check-config",
                "/etc/alertmanager/alertmanager.yml",
            ),
        ),
    ):
        completed = compose(*args, check=False)
        require(completed.returncode == 0, f"{label} validation failed")
        checks[label] = "PASS"
    return {
        "probe_success": probes,
        "backup_state_available": True,
        "backup_latest_attempt_success": True,
        "disk_probe_success": True,
        "certificate_days_remaining": round(days, 2),
        "prometheus_target_up": True,
        "alertmanager_ready": True,
        "configuration_checks": checks,
    }


def test_log_rotation_probe() -> dict[str, Any]:
    container = f"aic001-t3a-log-rotation-probe-{int(time.time())}"
    code = (
        "print('T3A_ROTATION_BEGIN_MARKER', flush=True)\n"
        "payload = 'T3A_ROTATION_LINE_' + ('x' * 180)\n"
        "for i in range(12000):\n"
        "    print(payload, i, flush=True)\n"
        "print('T3A_ROTATION_END_MARKER', flush=True)\n"
    )
    try:
        run(
            [
                "docker",
                "run",
                "--name",
                container,
                "--log-driver",
                "json-file",
                "--log-opt",
                "max-size=64k",
                "--log-opt",
                "max-file=3",
                "--network",
                "none",
                "--read-only",
                "--cap-drop=ALL",
                "--entrypoint",
                "python",
                "public.ecr.aws/docker/library/python@sha256:"
                "8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f",
                "-c",
                code,
            ],
            timeout=120,
        )
        logs = docker("logs", container, timeout=60).stdout
        require(
            "T3A_ROTATION_BEGIN_MARKER" not in logs, "log rotation retained the earliest marker"
        )
        require("T3A_ROTATION_END_MARKER" in logs, "log rotation lost the newest marker")
        return {
            "driver": "json-file",
            "max_size": "64k",
            "max_file": 3,
            "earliest_marker_rotated_out": True,
            "newest_marker_retained": True,
            "retained_log_bytes": len(logs.encode("utf-8")),
        }
    finally:
        docker("rm", "-f", container, check=False)


def test_logs_and_secret_scan() -> dict[str, Any]:
    # Generate one access-log record (not the access_log-off health endpoint)
    # so this scan also proves Edge logging works after an Edge recreation.
    access_check = https_request("/api/v1/health")
    require(access_check.status == 200, "health request before log scan failed")
    time.sleep(0.5)
    api_logs = compose("logs", "--no-color", "--no-log-prefix", "--tail", "500", "api").stdout
    api_lines = [line for line in api_logs.splitlines() if line.strip()]
    api_json_lines = 0
    api_non_json_lines = 0
    for line in api_lines:
        try:
            json.loads(line)
            api_json_lines += 1
        except json.JSONDecodeError:
            api_non_json_lines += 1
    require(api_json_lines > 0, "no structured API log records found")
    edge_logs = compose("logs", "--no-color", "--no-log-prefix", "--tail", "500", "edge").stdout
    edge_json_lines = 0
    edge_other_lines = 0
    for line in edge_logs.splitlines():
        if not line.strip():
            continue
        if line.startswith("{"):
            json.loads(line)
            edge_json_lines += 1
        else:
            edge_other_lines += 1
    require(edge_json_lines > 0, "no structured Edge access log records found")

    all_logs = compose("logs", "--no-color", "--tail", "1000").stdout
    leaked = scan_for_secret_leaks(all_logs)
    require(not leaked, f"credential values found in logs: {leaked}")

    containers = compose("ps", "-q").stdout.split()
    inspect = json.loads(docker("inspect", *containers).stdout)
    config_text = json.dumps([entry.get("Config", {}) for entry in inspect])
    env_leaks = scan_for_secret_leaks(config_text)
    require(not env_leaks, f"credential values found in container configuration: {env_leaks}")
    return {
        "api_log_lines": len(api_lines),
        "api_json_lines": api_json_lines,
        "api_non_json_lines": api_non_json_lines,
        "edge_json_lines": edge_json_lines,
        "edge_other_lines": edge_other_lines,
        "credential_values_found_in_logs": 0,
        "credential_values_found_in_container_config": 0,
    }


def api_outage_test() -> dict[str, Any]:
    wait_api_ready()
    wait_no_active_alerts()
    compose("stop", "api")
    try:
        wait_for(
            "Edge controlled 503 while API is stopped",
            lambda: (
                https_request("/api/v1/health").status == 503
                and "api_unreachable" in https_request("/api/v1/health").text()
            ),
            timeout=30,
        )
        wait_for_active_alert("T3AApiNotReady", present=True)
        wait_for_delivery("T3AApiNotReady", "firing")
    finally:
        compose("start", "api", check=False)
    wait_api_ready()
    wait_for_active_alert("T3AApiNotReady", present=False)
    wait_for_delivery("T3AApiNotReady", "resolved")
    return {
        "fault": "stopped T3-A API container",
        "edge_maintenance_status": 503,
        "alert_fired_and_delivered": "T3AApiNotReady",
        "recovery": "API restarted, Edge/API healthy, alert resolved",
    }


def database_and_backup_failure_test() -> dict[str, Any]:
    wait_api_ready()
    wait_no_active_alerts()
    compose("stop", "db")
    failed_backup_rc = None
    try:
        wait_for(
            "Edge API readiness 503 with not_ready body while DB is stopped",
            lambda: (
                health_ready().status == 503 and health_ready().json().get("status") == "not_ready"
            ),
            timeout=45,
        )
        wait_for_active_alert("T3ADatabaseUnreachable", present=True)
        wait_for_active_alert("T3AApiNotReady", present=True)
        wait_for_delivery("T3ADatabaseUnreachable", "firing")
        failed_backup = compose(
            "exec",
            "-T",
            "backup",
            "python3",
            "/opt/t3a/backup_restore.py",
            "backup-once",
            check=False,
            timeout=60,
        )
        failed_backup_rc = failed_backup.returncode
        require(failed_backup_rc != 0, "backup succeeded while the database was stopped")
        wait_for(
            "backup failure state visible to exporter",
            lambda: metric_value(metrics_text(), "t3a_backup_last_attempt_success") == 0,
            timeout=45,
        )
        wait_for_active_alert("T3ABackupFailed", present=True)
        wait_for_delivery("T3ABackupFailed", "firing")
    finally:
        compose("start", "db", check=False)
    wait_for(
        "T3-A DB container healthy",
        lambda: (
            docker(
                "inspect",
                "--format",
                "{{.State.Health.Status}}",
                compose("ps", "-q", "db").stdout.strip(),
            ).stdout.strip()
            == "healthy"
        ),
        timeout=60,
    )
    wait_api_ready()
    recovered = test_backup_once()
    wait_for(
        "backup success state visible to exporter",
        lambda: metric_value(metrics_text(), "t3a_backup_last_attempt_success") == 1,
        timeout=45,
    )
    wait_no_active_alerts()
    wait_for_delivery("T3ABackupFailed", "resolved")
    return {
        "fault": "stopped T3-A DB container",
        "edge_ready_status": 503,
        "alerts_fired": ["T3ADatabaseUnreachable", "T3AApiNotReady", "T3ABackupFailed"],
        "backup_failed_as_expected_rc": failed_backup_rc,
        "recovery": "DB restarted, API ready, on-demand backup succeeded and alerts resolved",
        "recovery_backup_id": recovered["backup_id"],
    }


def edge_outage_test() -> dict[str, Any]:
    wait_api_ready()
    wait_no_active_alerts()
    compose("stop", "edge")
    try:
        wait_for(
            "HTTPS refusal while Edge is stopped",
            lambda: _https_unreachable(),
            timeout=30,
        )
        wait_for_active_alert("T3AEdgeTLSUnavailable", present=True)
        wait_for_delivery("T3AEdgeTLSUnavailable", "firing")
    finally:
        compose("start", "edge", check=False)
    wait_for(
        "Edge HTTPS to return after restart",
        lambda: https_request("/healthz").status == 200,
        timeout=60,
    )
    wait_for_active_alert("T3AEdgeTLSUnavailable", present=False)
    wait_for_delivery("T3AEdgeTLSUnavailable", "resolved")
    return {
        "fault": "stopped T3-A Edge container",
        "https_unreachable_during_fault": True,
        "alert_fired_and_delivered": "T3AEdgeTLSUnavailable",
        "recovery": "Edge restarted, HTTPS 200, alert resolved",
    }


def _https_unreachable() -> bool:
    try:
        https_request("/healthz", timeout=3)
    except (OSError, urllib.error.URLError, TimeoutError):
        return True
    return False


def monitoring_target_outage_test() -> dict[str, Any]:
    wait_api_ready()
    wait_no_active_alerts()
    compose("stop", "ops-exporter")
    try:
        wait_for(
            "Prometheus exporter target to report down",
            lambda: _prometheus_exporter_up() is False,
            timeout=60,
        )
        wait_for_active_alert("T3AMonitoringTargetDown", present=True)
        wait_for_delivery("T3AMonitoringTargetDown", "firing")
    finally:
        compose("start", "ops-exporter", check=False)
    wait_for(
        "Prometheus exporter target to report up",
        lambda: _prometheus_exporter_up() is True,
        timeout=60,
    )
    wait_for_active_alert("T3AMonitoringTargetDown", present=False)
    wait_for_delivery("T3AMonitoringTargetDown", "resolved")
    return {
        "fault": "stopped T3-A ops-exporter container",
        "alert_fired_and_delivered": "T3AMonitoringTargetDown",
        "sink_independent_of_exporter": True,
        "recovery": "exporter restarted, target up, alert resolved",
    }


def _prometheus_exporter_up() -> bool:
    targets = internal_get_json("http://prometheus:9090/api/v1/targets")
    for target in targets.get("data", {}).get("activeTargets", []):
        if target.get("labels", {}).get("job") == "t3a-exporter":
            return target.get("health") == "up"
    return False


def test_database_privileges() -> dict[str, Any]:
    completed = run(
        [
            sys.executable,
            str(REPO_ROOT / "deploy" / "t3a" / "scripts" / "check-database-privileges.py"),
        ],
        timeout=120,
    )
    report = json.loads(completed.stdout)
    require(report.get("result") == "PASS", "database privilege check did not pass")
    checks = report.get("checks", {})
    return {
        "result": report.get("result"),
        "postgres_version": checks.get("postgres_version"),
        "alembic_version": checks.get("alembic_version"),
        "public_base_table_count": checks.get("public_base_table_count"),
        "application_table_count": checks.get("application_table_count"),
        "database_owner": checks.get("database_owner"),
        "public_schema_owner": checks.get("public_schema_owner"),
        "role_names": [role.get("name") for role in checks.get("roles", [])],
        "role_memberships": checks.get("role_memberships"),
        "privilege_matrix": checks.get("privilege_matrix"),
        "api_runtime_current_user": checks.get("api_runtime_connection", {}).get("current_user"),
        "negative_ddl_checks": checks.get("negative_ddl_checks"),
        "pg_hba_rules": checks.get("pg_hba_rules"),
    }


def test_rollback_bad_edge_image() -> dict[str, Any]:
    good_id = docker(
        "image", "inspect", "aic001-t3a-edge:local", "--format", "{{.Id}}"
    ).stdout.strip()
    require(good_id, "no good Edge image found")
    docker("tag", good_id, "aic001-t3a-edge:rollback-good")
    bad_id = ""
    try:
        docker(
            "build",
            "--pull=false",
            "-f",
            str(REPO_ROOT / "deploy" / "t3a" / "tests" / "rollback-bad-edge.Dockerfile"),
            "-t",
            "aic001-t3a-edge:rollback-bad",
            str(REPO_ROOT / "deploy" / "t3a" / "tests"),
            timeout=180,
        )
        bad_id = docker(
            "image", "inspect", "aic001-t3a-edge:rollback-bad", "--format", "{{.Id}}"
        ).stdout.strip()
        require(bad_id != good_id, "bad rollback fixture is identical to the good image")
        wait_no_active_alerts()
        compose("stop", "edge")
        docker("tag", bad_id, "aic001-t3a-edge:local")
        completed = compose(
            "up", "-d", "--no-build", "--force-recreate", "edge", check=False, timeout=120
        )
        require(completed.returncode == 0, "bad Edge release did not create a container")
        wait_for(
            "bad Edge release to fail startup",
            lambda: (
                "unknown directive" in compose("logs", "--tail", "80", "edge", check=False).stdout
                or "this_is_not_a_valid_nginx_directive"
                in compose("logs", "--tail", "80", "edge", check=False).stdout
            ),
            timeout=60,
        )
        try:
            failed_health = str(https_request("/healthz", timeout=3).status)
        except (OSError, urllib.error.URLError, TimeoutError):
            failed_health = "unreachable"
        require(
            failed_health != "200",
            "bad Edge release unexpectedly served its health endpoint",
        )
    finally:
        docker("tag", good_id, "aic001-t3a-edge:local")
        compose("stop", "edge", check=False)
        compose("up", "-d", "--no-build", "--force-recreate", "edge", check=False, timeout=120)
    wait_for(
        "good Edge image rollback to restore health",
        lambda: https_request("/healthz").status == 200,
        timeout=90,
    )
    wait_for(
        "bad Edge image rollback to restore a healthy container",
        lambda: (
            docker(
                "inspect",
                "--format",
                "{{.State.Health.Status}}",
                compose("ps", "-q", "edge").stdout.strip(),
            ).stdout.strip()
            == "healthy"
        ),
        timeout=90,
    )
    wait_no_active_alerts()
    docker("image", "rm", "aic001-t3a-edge:rollback-bad", check=False)
    docker("image", "rm", "aic001-t3a-edge:rollback-good", check=False)
    return {
        "good_image_id": good_id,
        "bad_image_id": bad_id,
        "bad_release_failed_startup": True,
        "bad_release_health_status": failed_health,
        "rollback_image_tag_restored": True,
        "rollback_health_restored": True,
        "fixture": "deploy/t3a/tests/rollback-bad-edge.Dockerfile",
    }


def main() -> int:
    if not CA_FILE.is_file() or not FOUNDER_PASSWORD_FILE.is_file():
        print("T3A runtime CA or synthetic founder credential is missing.", file=sys.stderr)
        return 2
    compose("up", "-d", "--no-build")
    wait_api_ready()
    protected_before = protected_snapshot()
    tests: list[tuple[str, Callable[[], dict[str, Any]]]] = [
        ("edge_tls_and_frontend", test_edge_tls_and_frontend),
        ("api_health_environment", test_api_health_environment),
        ("docs_and_ops_not_exposed", test_docs_and_ops_not_exposed),
        ("synthetic_auth_and_data", test_synthetic_auth_and_data),
        ("rate_limit", test_rate_limit),
        ("backup_on_demand", test_backup_once),
        ("monitoring_baseline", test_monitoring_baseline),
        ("log_rotation_behavior", test_log_rotation_probe),
        (
            "logs_and_secret_scan",
            test_logs_and_secret_scan,
        ),
        ("api_outage", api_outage_test),
        ("database_outage_and_backup_failure", database_and_backup_failure_test),
        ("edge_outage", edge_outage_test),
        ("monitoring_target_outage", monitoring_target_outage_test),
        ("database_privilege_invariants", test_database_privileges),
        ("rollback_bad_edge_image", test_rollback_bad_edge_image),
        ("logs_and_secret_scan_final", test_logs_and_secret_scan),
    ]
    started = time.time()
    results: list[dict[str, Any]] = []
    for test_id, test in tests:
        test_started = time.time()
        try:
            details = test()
            result = {"id": test_id, "status": "PASS", "details": details}
        except Exception as exc:
            result = {
                "id": test_id,
                "status": "FAIL",
                "error": f"{type(exc).__name__}: {str(exc)[:1200]}",
            }
        result["duration_seconds"] = round(time.time() - test_started, 3)
        results.append(result)
        print(
            json.dumps(
                {"event": "t3a_acceptance_step", "id": test_id, "status": result["status"]},
                ensure_ascii=False,
            ),
            flush=True,
        )
    # A failure may have interrupted a stop/start test; recover the stack for
    # the final protected-service check without hiding the failed result.
    compose("start", "api", "db", "edge", "ops-exporter", check=False)
    time.sleep(5)
    try:
        wait_for("final API readiness", lambda: health_ready().status == 200, timeout=60)
        final_health = "PASS"
    except AcceptanceFailure as exc:
        final_health = f"FAIL: {exc}"
        results.append(
            {
                "id": "final_api_readiness",
                "status": "FAIL",
                "error": str(exc),
            }
        )
    if final_health == "PASS":
        results.append(
            {
                "id": "final_api_readiness",
                "status": "PASS",
                "details": {"api_ready": True},
            }
        )
    protected_after = protected_snapshot()
    protected_unchanged = protected_after == protected_before
    results.append(
        {
            "id": "protected_services_unchanged",
            "status": "PASS" if protected_unchanged else "FAIL",
            "details": {
                "before": protected_before,
                "after": protected_after,
            },
        }
    )
    summary = {
        "total": len(results),
        "passed": sum(1 for item in results if item["status"] == "PASS"),
        "failed": sum(1 for item in results if item["status"] == "FAIL"),
    }
    report = {
        "schema_version": 1,
        "event": "t3a_runtime_acceptance",
        "environment": "T3-A local isolated staging",
        "started_at": datetime.fromtimestamp(started, tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
        "finished_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "total_duration_seconds": round(time.time() - started, 3),
        "summary": summary,
        "results": results,
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = RUNTIME / f"runtime-acceptance-{stamp}.json"
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "event": "t3a_runtime_acceptance_completed",
                "summary": summary,
                "report": str(output),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AcceptanceFailure as exc:
        print(
            json.dumps(
                {"event": "t3a_runtime_acceptance_failed", "error": str(exc)},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None
