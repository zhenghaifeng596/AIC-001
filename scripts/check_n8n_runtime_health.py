#!/usr/bin/env python3
"""Read-only check for AIC-001 S3 WF10 runtime-health integration.

This checks three things without changing application data:
1. n8n answers its own /healthz endpoint;
2. the published WF10 webhook returns a healthy runtime report;
3. the API health payload embedded in that report matches a direct API read.

It intentionally assumes the caller has already started the local API and the
isolated n8n runtime. It never starts, stops, installs, or modifies services.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any


class CheckError(RuntimeError):
    """A read-only contract check failed."""


def get_json(url: str, timeout: float) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "aic001-s3-wf10-check/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            status = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read()
        raise CheckError(f"HTTP {exc.code} from {url}: {body[:500]!r}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise CheckError(f"request failed for {url}: {exc}") from exc
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CheckError(f"non-JSON response from {url}: {exc}") from exc
    if not isinstance(payload, dict):
        raise CheckError(f"expected JSON object from {url}")
    return status, payload


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n8n-base", default="http://127.0.0.1:5678")
    parser.add_argument("--webhook-path", default="/webhook/aic001-wf10-health")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/api/v1/health")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    n8n_base = args.n8n_base.rstrip("/")
    webhook_url = n8n_base + "/" + args.webhook_path.lstrip("/")

    try:
        status, health = get_json(n8n_base + "/healthz", args.timeout)
        require(status == 200, f"n8n health returned HTTP {status}")
        require(health.get("status") == "ok", f"unexpected n8n health: {health}")

        status, report = get_json(webhook_url, max(args.timeout, 20.0))
        require(status == 200, f"WF10 webhook returned HTTP {status}")
        require(report.get("workflow_code") == "WF10", "workflow_code is not WF10")
        require(
            report.get("workflow_variant") == "runtime_health_minimal_v1",
            "workflow_variant is not runtime_health_minimal_v1",
        )
        require(report.get("healthy") is True, "WF10 report is not healthy")
        require(report.get("result") == "ok", "WF10 result is not ok")
        require(report.get("api_status") == "ok", "API status is not ok")
        require(report.get("database_status") == "ok", "database status is not ok")
        checked_at = report.get("checked_at")
        require(isinstance(checked_at, str), "checked_at is missing")
        datetime.fromisoformat(checked_at.replace("Z", "+00:00"))

        status, api_health = get_json(args.api_url, args.timeout)
        require(status == 200, f"API health returned HTTP {status}")
        api_field_map = {
            "service": "service",
            "api_version": "version",
            "environment": "environment",
        }
        for report_key, api_key in api_field_map.items():
            require(
                report.get(report_key) == api_health.get(api_key),
                f"WF10 field {report_key} differs from direct API read",
            )

        result = {
            "n8n_base": n8n_base,
            "webhook_url": webhook_url,
            "api_url": args.api_url,
            "n8n_health_http_status": 200,
            "n8n_health": health,
            "webhook_http_status": 200,
            "wf10_report": report,
            "direct_api_health": api_health,
            "passed": True,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except CheckError as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
