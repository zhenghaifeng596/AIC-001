#!/usr/bin/env python3
"""Read-only authenticated check for AIC-001 S3 WF10 runtime-health V2.2 auditable.

The token is read from a file and is never printed. The script does not start,
stop, install, publish, unpublish, or modify any service or workflow. It checks:
1. n8n /healthz and the direct AIC-001 API health endpoint;
2. the V2.2 webhook denies missing and wrong credentials with HTTP 403;
3. a correct credential returns HTTP 200 with a healthy report matching the API;
4. optionally, a temporary published failure workflow returns a structured 503
   with error_http_code equal to the expected upstream error status.

V2.2 uses Webhook node typeVersion 2.3, which replaces the header consumed for
built-in authentication with **hidden** in the node output, while execution
history/logging remains enabled. This HTTP-level script cannot verify storage
redaction; that is checked separately against the isolated n8n database.
"""

from __future__ import annotations

import argparse
import json
import stat
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_HEADER = "X-AIC001-WF10-Token"
WRONG_TOKEN = "aic001-invalid-token"
EXPECTED_VARIANT = "runtime_health_authenticated_v2"
EXPECTED_REVISION = "v2.2-auditable"
USER_AGENT = "aic001-s3-wf10-auth-v2.2-check/1.0"


class CheckError(RuntimeError):
    """A read-only contract check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def redact(text: str, token: str) -> str:
    if token:
        text = text.replace(token, "<redacted>")
    return text


def http_get(
    url: str,
    headers: dict[str, str] | None,
    timeout: float,
) -> tuple[int, str]:
    request_headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CheckError(f"request failed for {url}: {type(exc).__name__}") from exc


def parse_json(body: str, label: str) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise CheckError(f"non-JSON response from {label}: {exc.msg}") from exc
    require(isinstance(payload, dict), f"expected JSON object from {label}")
    return payload


def read_token(path: str) -> tuple[str, list[str]]:
    token_path = Path(path).expanduser()
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise CheckError(f"cannot read token file: {type(exc).__name__}") from exc
    require(bool(token), "token file is empty")
    warnings: list[str] = []
    try:
        mode = stat.S_IMODE(token_path.stat().st_mode)
    except OSError:
        mode = 0
    if mode & 0o077:
        warnings.append("token file is accessible by group/other; chmod 600 recommended")
    return token, warnings


def check_healthy_report(report: dict[str, Any], api_health: dict[str, Any]) -> None:
    require(report.get("workflow_code") == "WF10", "workflow_code is not WF10")
    require(
        report.get("workflow_variant") == EXPECTED_VARIANT,
        f"workflow_variant is not {EXPECTED_VARIANT}",
    )
    require(
        report.get("workflow_revision") == EXPECTED_REVISION,
        f"workflow_revision is not {EXPECTED_REVISION}",
    )
    execution_id = report.get("execution_id")
    require(
        isinstance(execution_id, (str, int)) and str(execution_id).isdigit(),
        "execution_id is missing or invalid",
    )
    require(report.get("healthy") is True, "WF10 report is not healthy")
    require(report.get("result") == "ok", "WF10 result is not ok")
    require(report.get("api_status") == "ok", "API status is not ok")
    require(report.get("database_status") == "ok", "database status is not ok")
    checked_at = report.get("checked_at")
    require(isinstance(checked_at, str), "checked_at is missing")
    datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
    field_map = {
        "service": "service",
        "api_version": "version",
        "environment": "environment",
    }
    for report_key, api_key in field_map.items():
        require(
            report.get(report_key) == api_health.get(api_key),
            f"WF10 field {report_key} differs from direct API read",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n8n-base", default="http://127.0.0.1:5678")
    parser.add_argument("--webhook-path", default="/webhook/aic001-wf10-health-v2-auditable")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/api/v1/health")
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--header-name", default=DEFAULT_HEADER)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--failure-webhook-path")
    parser.add_argument("--expected-failure-response-status", type=int, default=503)
    parser.add_argument("--expected-upstream-error-status", type=int, default=404)
    args = parser.parse_args()

    n8n_base = args.n8n_base.rstrip("/")
    webhook_url = n8n_base + "/" + args.webhook_path.lstrip("/")
    failure_url = (
        n8n_base + "/" + args.failure_webhook_path.lstrip("/")
        if args.failure_webhook_path
        else None
    )
    webhook_timeout = max(args.timeout, 20.0)
    upstream_error_text = str(args.expected_upstream_error_status)

    try:
        token, warnings = read_token(args.token_file)

        status, n8n_health_body = http_get(n8n_base + "/healthz", None, args.timeout)
        require(status == 200, f"n8n health returned HTTP {status}")
        n8n_health = parse_json(n8n_health_body, "n8n /healthz")
        require(n8n_health.get("status") == "ok", "unexpected n8n health payload")

        status, api_health_body = http_get(args.api_url, None, args.timeout)
        require(status == 200, f"API health returned HTTP {status}")
        api_health = parse_json(api_health_body, "direct API health")
        require(api_health.get("status") == "ok", "direct API status is not ok")
        require(api_health.get("database") == "ok", "direct API database is not ok")

        no_auth_status, no_auth_body = http_get(webhook_url, None, webhook_timeout)
        require(
            no_auth_status == 403,
            f"request without auth returned HTTP {no_auth_status}, expected 403",
        )

        wrong_auth_status, wrong_auth_body = http_get(
            webhook_url,
            {args.header_name: WRONG_TOKEN},
            webhook_timeout,
        )
        require(
            wrong_auth_status == 403,
            f"request with wrong token returned HTTP {wrong_auth_status}, expected 403",
        )

        good_status, good_body = http_get(
            webhook_url,
            {"Accept": "application/json", args.header_name: token},
            webhook_timeout,
        )
        require(good_status == 200, f"V2 webhook returned HTTP {good_status}")
        require(
            token not in good_body,
            "V2 webhook response echoed the temporary token",
        )
        report = parse_json(good_body, "V2 webhook")
        check_healthy_report(report, api_health)

        failure_check: dict[str, Any] | None = None
        if failure_url is not None:
            failure_no_auth_status, _ = http_get(failure_url, None, webhook_timeout)
            require(
                failure_no_auth_status == 403,
                "failure workflow did not deny a request without auth",
            )
            failure_status, failure_body = http_get(
                failure_url,
                {"Accept": "application/json", args.header_name: token},
                webhook_timeout,
            )
            require(
                failure_status == args.expected_failure_response_status,
                f"failure workflow returned HTTP {failure_status}, expected "
                f"{args.expected_failure_response_status}",
            )
            require(
                token not in failure_body,
                "failure response echoed the temporary token",
            )
            failure_report = parse_json(failure_body, "V2 failure webhook")
            require(
                failure_report.get("workflow_variant") == EXPECTED_VARIANT,
                "failure report variant is not the V2 variant",
            )
            require(
                failure_report.get("workflow_revision") == EXPECTED_REVISION,
                f"failure report revision is not {EXPECTED_REVISION}",
            )
            failure_execution_id = failure_report.get("execution_id")
            require(
                isinstance(failure_execution_id, (str, int))
                and str(failure_execution_id).isdigit(),
                "failure execution_id is missing or invalid",
            )
            require(
                failure_report.get("healthy") is False,
                "failure report is not marked unhealthy",
            )
            require(
                failure_report.get("result") == "error",
                "failure report result is not error",
            )
            description = str(failure_report.get("error_description", ""))
            require(
                upstream_error_text in description,
                f"failure description does not mention upstream {upstream_error_text}",
            )
            require(
                failure_report.get("error_http_code") == args.expected_upstream_error_status,
                "failure error_http_code does not equal the expected upstream status",
            )
            failure_check = {
                "webhook_url": failure_url,
                "no_auth_http_status": failure_no_auth_status,
                "correct_token_http_status": failure_status,
                "failure_report": failure_report,
                "error_http_code_checked": True,
            }

        result = {
            "n8n_base": n8n_base,
            "webhook_url": webhook_url,
            "api_url": args.api_url,
            "n8n_health_http_status": 200,
            "n8n_health": n8n_health,
            "direct_api_health_http_status": 200,
            "direct_api_health": api_health,
            "auth_checks": {
                "header_name": args.header_name,
                "no_auth": {
                    "http_status": no_auth_status,
                    "body": redact(no_auth_body, token).strip()[:200],
                },
                "wrong_token": {
                    "http_status": wrong_auth_status,
                    "body": redact(wrong_auth_body, token).strip()[:200],
                },
                "correct_token": {
                    "http_status": good_status,
                    "wf10_report": report,
                    "token_echoed_in_response": False,
                },
            },
            "failure_path": failure_check,
            "expected_workflow_revision": EXPECTED_REVISION,
            "warnings": warnings,
            "passed": True,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except CheckError as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
