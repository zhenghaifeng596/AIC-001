#!/usr/bin/env python3
"""Create idempotent synthetic T3-A data through the isolated HTTPS API.

The script never prints or persists the synthetic founder password or the JWT.
T2 runtime/approval/tool features remain disabled in T3-A; only authentication,
task and knowledge APIs are exercised.
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = os.environ.get("T3A_API_BASE_URL", "https://127.0.0.1:8443").rstrip("/")
RUNTIME_DIR = os.environ.get("T3A_RUNTIME_DIR", str(Path.home() / "AIC001-T3A-Runtime-20270102"))
CA_FILE = os.environ.get("T3A_CA_FILE", str(Path(RUNTIME_DIR) / "secrets" / "tls_ca_cert"))
FOUNDER_PASSWORD_FILE = os.environ.get(
    "T3A_FOUNDER_PASSWORD_FILE",
    str(Path(RUNTIME_DIR) / "secrets" / "synthetic_founder_password"),
)
FOUNDER_EMAIL = "t3a-founder@example.com"
FOUNDER_DISPLAY_NAME = "T3A Synthetic Founder"
PREFIX = "[T3A-SYNTHETIC]"
SYNTHETIC_TASKS = (
    (
        f"{PREFIX} Staging health verification",
        "Synthetic T3-A task used only to verify task persistence and logs.",
    ),
    (
        f"{PREFIX} Backup and restore data check",
        "Synthetic T3-A task used only as backup and restore data.",
    ),
    (
        f"{PREFIX} Failure and recovery regression",
        "Synthetic T3-A task used only for regression verification.",
    ),
)
SYNTHETIC_DOCS = (
    (
        f"{PREFIX} Operations runbook sample",
        "This is synthetic T3-A content. It contains no real user or production data.",
        ["t3a", "synthetic", "operations"],
    ),
    (
        f"{PREFIX} Backup verification sample",
        "This synthetic document verifies that knowledge content survives encrypted "
        "backup and restore.",
        ["t3a", "synthetic", "backup"],
    ),
    (
        f"{PREFIX} Isolation verification sample",
        "This synthetic document is stored only in the new T3-A PostgreSQL database.",
        ["t3a", "synthetic", "isolation"],
    ),
)


class SeedError(RuntimeError):
    pass


def _ssl_context() -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=CA_FILE)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def _request(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    token: str | None = None,
    sensitive: bool = False,
) -> tuple[int, dict[str, Any]]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        API_BASE + path,
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, context=_ssl_context(), timeout=15) as response:
            raw = response.read()
            return int(response.status), (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        if sensitive:
            raise SeedError(f"authentication request failed with HTTP {exc.code}") from exc
        detail: object = None
        try:
            parsed = json.loads(raw) if raw else None
            if isinstance(parsed, dict):
                detail = parsed.get("detail")
        except json.JSONDecodeError:
            detail = None
        message = f"{method} {path} failed with HTTP {exc.code}"
        if detail is not None:
            message += f": {json.dumps(detail, ensure_ascii=False)[:1000]}"
        raise SeedError(message) from exc
    except urllib.error.URLError as exc:
        raise SeedError(f"{method} {path} failed with a network error") from exc


def _wait_for_api() -> dict[str, Any]:
    last_error = "not attempted"
    for _attempt in range(30):
        try:
            status, body = _request("GET", "/api/v1/health")
            if status == 200 and body.get("status") == "ok":
                return body
            last_error = f"health returned HTTP {status}"
        except SeedError as exc:
            last_error = str(exc)
        time.sleep(2)
    raise SeedError(f"T3-A API did not become healthy: {last_error}")


def _bootstrap_then_login() -> tuple[str, dict[str, Any]]:
    password = Path(FOUNDER_PASSWORD_FILE).read_text(encoding="utf-8").strip()
    if len(password) < 12:
        raise SeedError("synthetic founder password file is invalid")
    request_body = {
        "email": FOUNDER_EMAIL,
        "display_name": FOUNDER_DISPLAY_NAME,
        "password": password,
    }
    try:
        _request(
            "POST",
            "/api/v1/auth/bootstrap",
            body=request_body,
            sensitive=True,
        )
    except SeedError as exc:
        if "HTTP 409" not in str(exc):
            raise
    status, login = _request(
        "POST",
        "/api/v1/auth/login",
        body={"email": FOUNDER_EMAIL, "password": password},
        sensitive=True,
    )
    if status != 200 or not isinstance(login.get("access_token"), str):
        raise SeedError("synthetic founder login did not return a token")
    token = login["access_token"]
    status, me = _request("GET", "/api/v1/auth/me", token=token)
    if status != 200 or me.get("role") != "founder":
        raise SeedError("synthetic founder identity verification failed")
    return token, me


def _list_items(token: str, path: str) -> list[dict[str, Any]]:
    status, body = _request("GET", path, token=token)
    if status != 200 or not isinstance(body.get("items"), list):
        raise SeedError(f"list request failed for {path}")
    return [item for item in body["items"] if isinstance(item, dict)]


def main() -> int:
    health = _wait_for_api()
    if health.get("environment") != "staging":
        raise SeedError("T3-A API environment is not explicitly 'staging'")
    if health.get("database") != "ok":
        raise SeedError("T3-A API database health is not ok")
    token, me = _bootstrap_then_login()
    del me

    existing_tasks = _list_items(token, "/api/v1/tasks?limit=100&offset=0")
    existing_titles = {str(item.get("title")) for item in existing_tasks if item.get("title")}
    created_tasks = 0
    for title, description in SYNTHETIC_TASKS:
        if title in existing_titles:
            continue
        status, _ = _request(
            "POST",
            "/api/v1/tasks",
            body={
                "title": title,
                "description": description,
                "priority": 3,
                "input_data": {"synthetic": True, "environment": "t3a"},
            },
            token=token,
        )
        if status != 201:
            raise SeedError("synthetic task creation failed")
        created_tasks += 1

    existing_docs = _list_items(token, "/api/v1/knowledge/docs?limit=100&offset=0")
    existing_doc_titles = {str(item.get("title")) for item in existing_docs if item.get("title")}
    created_docs = 0
    for title, content, tags in SYNTHETIC_DOCS:
        if title in existing_doc_titles:
            continue
        status, _ = _request(
            "POST",
            "/api/v1/knowledge/docs",
            body={
                "title": title,
                "content": content,
                "excerpt": content[:120],
                "mime_type": "text/plain",
                "tags": tags,
            },
            token=token,
        )
        if status != 201:
            raise SeedError("synthetic knowledge document creation failed")
        created_docs += 1

    status, health_after = _request("GET", "/api/v1/health/ready")
    if status != 200 or health_after.get("status") != "ready":
        raise SeedError("T3-A readiness probe failed after seeding")
    summary = {
        "event": "t3a_synthetic_seed_completed",
        "environment": health.get("environment"),
        "founder": FOUNDER_EMAIL,
        "created_tasks": created_tasks,
        "created_knowledge_docs": created_docs,
        "existing_synthetic_tasks": len(
            existing_titles.intersection({t for t, _ in SYNTHETIC_TASKS})
        ),
        "existing_synthetic_docs": len(
            existing_doc_titles.intersection({t for t, _, _ in SYNTHETIC_DOCS})
        ),
        "note": (
            "Synthetic data only; T2 runtime, approvals, tools and live models remain disabled."
        ),
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SeedError as exc:
        print(
            json.dumps(
                {"event": "t3a_synthetic_seed_failed", "error": str(exc)},
                ensure_ascii=False,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None
