#!/usr/bin/env python3
"""Read-only HTTP check for the AIC-001 WF01-WF04 copywriting business flow.

Reads the webhook token and the member JWT from files; never prints either.
It verifies webhook authentication, the success path's real agent output and
persisted task/log state, and a handled failure after task creation.

The optional live model call is performed by the running API service while the
success webhook is triggered; this script itself only makes HTTP requests.
"""

from __future__ import annotations

import argparse
import json
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_HEADER = "X-AIC001-WF04-Token"
WRONG_TOKEN = "aic001-invalid-copywriting-flow-token"
EXPECTED_CODE = "WF01-WF04"
EXPECTED_VARIANT = "copywriting_task_flow_authenticated_v1"
EXPECTED_REVISION = "v1.0-candidate"
CURRENT_USER_AGENT = "aic001-s3-wf01-wf04-copywriting-check/1.0"


class CheckError(RuntimeError):
    """A read-only contract check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def http_json(
    method: str,
    url: str,
    headers: dict[str, str] | None,
    timeout: float,
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any] | list[Any] | str]:
    request_headers = {"Accept": "application/json", "User-Agent": CURRENT_USER_AGENT}
    if headers:
        request_headers.update(headers)
    data = None
    if body is not None:
        request_headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return response.status, _parse_body(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        return exc.code, _parse_body(raw)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CheckError(f"request failed for {url}: {type(exc).__name__}") from exc


def _parse_body(raw: str) -> dict[str, Any] | list[Any] | str:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def parse_object(raw: str | dict[str, Any] | list[Any], label: str) -> dict[str, Any]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CheckError(f"non-JSON response body from {label}") from exc
    require(isinstance(raw, dict), f"expected JSON object from {label}")
    return raw


def parse_array(raw: str | dict[str, Any] | list[Any], label: str) -> list[Any]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CheckError(f"non-JSON response body from {label}") from exc
    require(isinstance(raw, list), f"expected JSON array from {label}")
    return raw


def read_token(path: str, label: str) -> tuple[str, list[str]]:
    token_path = Path(path).expanduser()
    try:
        token = token_path.read_text(encoding="utf-8").strip()
        mode = stat.S_IMODE(token_path.stat().st_mode)
    except OSError as exc:
        raise CheckError(f"cannot read {label} file: {type(exc).__name__}") from exc
    require(bool(token), f"{label} file is empty")
    warnings: list[str] = []
    if mode & 0o077:
        warnings.append(f"{label} file is accessible by group/other; chmod 600 recommended")
    return token, warnings


def load_json(path: str) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CheckError(f"cannot read JSON payload: {type(exc).__name__}") from exc
    require(isinstance(value, dict), "request payload must be a JSON object")
    return value


def read_task(
    task_id: str,
    api_base: str,
    api_token: str,
    timeout: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    headers = {"Authorization": f"Bearer {api_token}"}
    status, raw_task = http_json("GET", f"{api_base}/api/v1/tasks/{task_id}", headers, timeout)
    require(status == 200, f"task read returned HTTP {status}")
    task = parse_object(raw_task, "task")
    status, raw_logs = http_json(
        "GET", f"{api_base}/api/v1/tasks/{task_id}/logs?limit=100", headers, timeout
    )
    require(status == 200, f"task log read returned HTTP {status}")
    logs = parse_object(raw_logs, "task logs")
    items = logs.get("items")
    require(isinstance(items, list), "task logs payload has no items list")
    return task, items


def check_success_report(report: dict[str, Any], api_token: str, webhook_token: str) -> None:
    require(report.get("workflow_code") == EXPECTED_CODE, "workflow_code is not WF01-WF04")
    require(report.get("workflow_variant") == EXPECTED_VARIANT, "workflow_variant mismatch")
    require(report.get("workflow_revision") == EXPECTED_REVISION, "workflow_revision mismatch")
    require(str(report.get("execution_id", "")).isdigit(), "execution_id is missing or invalid")
    require(report.get("task_status") == "completed", "success report task_status is not completed")
    require(report.get("specialist_slug") == "specialist-copywriting", "specialist_slug mismatch")
    for field in ("task_id", "task_number", "output_id", "output_type", "output_content", "result"):
        require(bool(report.get(field)), f"success report field {field} is empty")
    require(
        report.get("result_summary") and isinstance(report["result_summary"], str),
        "success report result_summary is missing",
    )
    require(
        isinstance(report.get("result"), dict),
        "success report result is not a structured object",
    )
    model_call = report.get("model_call")
    require(isinstance(model_call, dict), "success report has no model_call")
    require(model_call.get("model"), "model_call has no model")
    require(
        isinstance(model_call.get("total_tokens"), int) and model_call["total_tokens"] > 0,
        "model_call has no tokens",
    )
    require(model_call.get("cost_usd") is not None, "model_call has no cost")
    output_content = report.get("output_content")
    require(isinstance(output_content, str), "output_content is not a string")
    try:
        output_payload = json.loads(output_content)
    except json.JSONDecodeError as exc:
        raise CheckError("output_content is not valid JSON") from exc
    require(isinstance(output_payload, dict), "output_content JSON is not an object")
    for required in ("summary", "headline", "body", "variants", "compliance_notes"):
        require(bool(output_payload.get(required)), f"copywriting output field {required} is empty")
    require(report.get("output_type") == "copywriting_deliverable", "output_type mismatch")
    require(api_token not in json.dumps(report, ensure_ascii=False), "report echoed the API token")
    require(
        webhook_token not in json.dumps(report, ensure_ascii=False),
        "report echoed the webhook token",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n8n-base", default="http://127.0.0.1:5678")
    parser.add_argument("--webhook-path", default="/webhook/aic001-wf01-wf04-copywriting-v1")
    parser.add_argument("--api-base", default="http://127.0.0.1:18081")
    parser.add_argument("--webhook-token-file", required=True)
    parser.add_argument("--api-token-file", required=True)
    parser.add_argument("--success-request-file", required=True)
    parser.add_argument("--failure-request-file", required=True)
    parser.add_argument("--header-name", default=DEFAULT_HEADER)
    parser.add_argument("--timeout", type=float, default=20.0)
    args = parser.parse_args()

    n8n_base = args.n8n_base.rstrip("/")
    api_base = args.api_base.rstrip("/")
    webhook_url = n8n_base + "/" + args.webhook_path.lstrip("/")
    try:
        webhook_token, warnings = read_token(args.webhook_token_file, "webhook token")
        api_token, api_warnings = read_token(args.api_token_file, "API token")
        warnings.extend(api_warnings)
        success_request = load_json(args.success_request_file)
        failure_request = load_json(args.failure_request_file)

        status, n8n_health_raw = http_json("GET", n8n_base + "/healthz", None, args.timeout)
        require(status == 200, f"n8n health returned HTTP {status}")
        n8n_health = parse_object(n8n_health_raw, "n8n health")
        require(n8n_health.get("status") == "ok", "n8n health status is not ok")

        status, api_health_raw = http_json("GET", api_base + "/api/v1/health", None, args.timeout)
        require(status == 200, f"API health returned HTTP {status}")
        api_health = parse_object(api_health_raw, "API health")
        require(api_health.get("status") == "ok", "API health status is not ok")
        require(api_health.get("database") == "ok", "API database is not ok")

        unauth_tasks_status, _ = http_json(
            "GET", api_base + "/api/v1/tasks?limit=1", None, args.timeout
        )
        require(
            unauth_tasks_status in {401, 403},
            f"tasks API without auth returned HTTP {unauth_tasks_status}",
        )

        no_auth_status, _ = http_json("POST", webhook_url, None, args.timeout, success_request)
        require(no_auth_status == 403, f"webhook without auth returned HTTP {no_auth_status}")
        wrong_auth_status, _ = http_json(
            "POST",
            webhook_url,
            {args.header_name: WRONG_TOKEN},
            args.timeout,
            success_request,
        )
        require(
            wrong_auth_status == 403,
            f"webhook with wrong token returned HTTP {wrong_auth_status}",
        )

        webhook_headers = {"Accept": "application/json", args.header_name: webhook_token}
        success_status, success_raw = http_json(
            "POST", webhook_url, webhook_headers, 180.0, success_request
        )
        require(success_status == 200, f"success webhook returned HTTP {success_status}")
        success_report = parse_object(success_raw, "success webhook")
        check_success_report(success_report, api_token, webhook_token)

        success_task, success_logs = read_task(
            success_report["task_id"], api_base, api_token, args.timeout
        )
        require(success_task.get("status") == "completed", "persisted task is not completed")
        require(
            success_task.get("result_summary") == success_report.get("result_summary"),
            "persisted task result_summary differs from the workflow report",
        )
        success_events = [item.get("event_type") for item in success_logs]
        for required_event in (
            "task.created",
            "specialist.run_started",
            "specialist.run_completed",
        ):
            require(
                required_event in success_events,
                f"success task logs are missing event {required_event}",
            )

        failure_status, failure_raw = http_json(
            "POST", webhook_url, webhook_headers, args.timeout, failure_request
        )
        require(failure_status == 503, f"failure webhook returned HTTP {failure_status}")
        failure_report = parse_object(failure_raw, "failure webhook")
        require(failure_report.get("result") == "error", "failure report result is not error")
        require(failure_report.get("completed") is False, "failure report is not completed=false")
        require(
            failure_report.get("failed_step") == "specialist_run",
            "failure report failed_step is not specialist_run",
        )
        require(
            failure_report.get("error_http_code") == 409,
            "failure report error_http_code is not 409",
        )
        failure_task_id = failure_report.get("task_id")
        require(bool(failure_task_id), "failure report has no task_id")
        failure_task, failure_logs = read_task(failure_task_id, api_base, api_token, args.timeout)
        require(
            failure_task.get("status") != "completed",
            "failed business flow task must not be marked completed",
        )
        failure_events = [item.get("event_type") for item in failure_logs]
        require(
            "specialist.run_completed" not in failure_events,
            "failure task logs contain specialist.run_completed",
        )
        require(
            webhook_token not in json.dumps(failure_report, ensure_ascii=False),
            "failure report echoed the webhook token",
        )
        require(
            api_token not in json.dumps(failure_report, ensure_ascii=False),
            "failure report echoed the API token",
        )

        result = {
            "n8n_base": n8n_base,
            "api_base": api_base,
            "webhook_url": webhook_url,
            "n8n_health": n8n_health,
            "api_health": {
                "service": api_health.get("service"),
                "version": api_health.get("version"),
                "environment": api_health.get("environment"),
                "status": api_health.get("status"),
                "database": api_health.get("database"),
            },
            "auth_checks": {
                "tasks_api_without_auth_status": unauth_tasks_status,
                "webhook_without_auth_status": no_auth_status,
                "webhook_with_wrong_token_status": wrong_auth_status,
                "webhook_success_status": success_status,
                "webhook_failure_status": failure_status,
            },
            "success_report": success_report,
            "success_task": success_task,
            "success_task_log_events": success_events,
            "success_task_logs": success_logs,
            "failure_report": failure_report,
            "failure_task": failure_task,
            "failure_task_log_events": failure_events,
            "failure_task_logs": failure_logs,
            "warnings": warnings,
            "passed": True,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (CheckError, ValueError, KeyError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
