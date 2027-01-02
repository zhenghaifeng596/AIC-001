#!/usr/bin/env python3
"""Offline completeness check for the AIC-001 S5 eight-department responsibility mapping.

This tool is read-only and offline: it reads JSON files only. It does not
connect to the network, a database, a service or a model, and it never prints
or stores credentials.

Modes:
  --mapping FILE          Validate a founder-confirmed mapping file.
                          Exit 0 = PASS (8/8 confirmed and complete); 1 = FAIL.
  --draft-report FILE     Report the current planning draft status. This mode
                          always exits 1 because a draft is not a confirmation.
  --available-agents FILE Optional JSON list of known agent slugs (for example
                          exported read-only from GET /api/v1/agents). When
                          provided, each responsible agent slug must exist.
  --self-test             Run built-in positive and negative checks using
                          synthetic fixtures only; exit 0 if all behave as expected.

Confirmed mapping schema (JSON object):
{
  "schema_version": "aic001.s5.department_responsibility_mapping/1.0",
  "status": "CONFIRMED_BY_FOUNDER",
  "decision_reference": "<founder decision record or message reference>",
  "departments": [
    {
      "department_id": "strategy",
      "department_name": "战略与管理部",
      "responsible_agent_slug": "ai-general-manager",
      "responsible_agent_name": "AI总经理",
      "responsibility_scope": "<non-empty scope confirmed by the founder>",
      "confirmed_by_founder": true
    }
    // exactly the eight business departments defined below
  ]
}

This check proves mapping completeness and, optionally, agent-slug existence
against a supplied list. It does not verify database state or founder intent by
itself; those are separate S5-6 evidence steps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TOOL_VERSION = "1.0"
CONFIRMED_STATUS = "CONFIRMED_BY_FOUNDER"
EXPECTED_DEPARTMENTS: dict[str, str] = {
    "strategy": "战略与管理部",
    "market_research": "市场研究部",
    "content_marketing": "内容营销部",
    "sales_customer_service": "销售与客服部",
    "product_rd": "产品研发部",
    "operations": "运营管理部",
    "finance": "财务分析部",
    "hr_admin": "行政人事部",
}
AGENT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,79}$")
SEED_AGENT_SLUGS = (
    "ai-general-manager",
    "head-market-research",
    "head-content-marketing",
    "head-technology-automation",
    "specialist-market-research",
    "specialist-content-planning",
    "specialist-copywriting",
    "specialist-image-video",
    "specialist-technology-planning",
    "specialist-automation-engineering",
    "specialist-quality-review",
)


class CheckInputError(ValueError):
    """The supplied JSON cannot be interpreted by this tool."""


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_available_agents(data: Any) -> set[str]:
    """Accept a list of slugs, a list of agent objects, or {'agents'/'items': [...]}."""
    if isinstance(data, dict):
        data = data.get("agents", data.get("items", data.get("slugs")))
    if not isinstance(data, list):
        raise CheckInputError(
            "available-agents JSON must be a list or an object with an agents/items/slugs list"
        )
    slugs: set[str] = set()
    for item in data:
        if isinstance(item, str):
            slugs.add(item)
        elif isinstance(item, dict) and isinstance(item.get("slug"), str):
            slugs.add(item["slug"])
        else:
            raise CheckInputError("available-agents entries must be slugs or objects with a slug")
    return slugs


def validate_confirmed(mapping: Any, available_agents: set[str] | None = None) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    rows_out: list[dict[str, Any]] = []

    if not isinstance(mapping, dict):
        return {
            "passed": False,
            "errors": ["mapping JSON must be an object"],
            "warnings": [],
            "departments": [],
        }

    if mapping.get("status") != CONFIRMED_STATUS:
        errors.append(f"top-level status must be {CONFIRMED_STATUS!r}")
    reference = mapping.get("decision_reference")
    if not isinstance(reference, str) or not reference.strip():
        errors.append("decision_reference must be a non-empty string")

    departments = mapping.get("departments")
    if not isinstance(departments, list):
        errors.append("departments must be a list")
        departments = []

    seen: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(departments):
        if not isinstance(row, dict):
            errors.append(f"departments[{index}] must be an object")
            continue
        department_id = row.get("department_id")
        if not isinstance(department_id, str) or not department_id:
            errors.append(f"departments[{index}].department_id is missing")
            continue
        if department_id in seen:
            errors.append(f"duplicate department_id: {department_id}")
            continue
        seen[department_id] = row
        if department_id not in EXPECTED_DEPARTMENTS:
            errors.append(f"unknown department_id: {department_id}")

    confirmed_count = 0
    for department_id, expected_name in EXPECTED_DEPARTMENTS.items():
        row = seen.get(department_id)
        if row is None:
            errors.append(f"missing department: {department_id} ({expected_name})")
            continue

        name = row.get("department_name")
        if name != expected_name:
            errors.append(
                f"{department_id}: department_name must be {expected_name!r}, got {name!r}"
            )

        scope = row.get("responsibility_scope")
        if not isinstance(scope, str) or not scope.strip():
            errors.append(f"{department_id}: responsibility_scope must be non-empty")

        agent_slug = row.get("responsible_agent_slug")
        if not isinstance(agent_slug, str) or not AGENT_SLUG_RE.fullmatch(agent_slug):
            errors.append(f"{department_id}: responsible_agent_slug is missing or invalid")
        agent_name = row.get("responsible_agent_name")
        if not isinstance(agent_name, str) or not agent_name.strip():
            errors.append(f"{department_id}: responsible_agent_name must be non-empty")

        is_confirmed = row.get("confirmed_by_founder") is True
        if not is_confirmed:
            errors.append(f"{department_id}: confirmed_by_founder must be true")
        else:
            confirmed_count += 1

        if (
            is_confirmed
            and available_agents is not None
            and isinstance(agent_slug, str)
            and agent_slug not in available_agents
        ):
            errors.append(
                f"{department_id}: agent slug not found in available agents: {agent_slug}"
            )

        rows_out.append(
            {
                "department_id": department_id,
                "department_name": expected_name,
                "responsible_agent_slug": agent_slug,
                "responsible_agent_name": agent_name,
                "confirmed": is_confirmed,
            }
        )

    if available_agents is None:
        warnings.append(
            "available-agents was not supplied: agent existence in a database or seed list "
            "was not checked"
        )

    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "confirmed_departments": confirmed_count,
        "expected_departments": len(EXPECTED_DEPARTMENTS),
        "departments": rows_out,
    }


def report_draft(draft: Any) -> dict[str, Any]:
    """Report the status of the planning draft without treating it as confirmed."""
    if not isinstance(draft, dict):
        return {
            "passed": False,
            "status": "NOT_READY",
            "errors": ["draft JSON must be an object"],
            "departments": [],
        }

    rows = draft.get("mapping_draft")
    if not isinstance(rows, list):
        return {
            "passed": False,
            "status": "NOT_READY",
            "errors": ["mapping_draft must be a list"],
            "departments": [],
        }

    errors: list[str] = []
    details: list[dict[str, Any]] = []
    seen: set[str] = set()
    candidates = 0
    uncovered = 0
    pending_confirmation = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"mapping_draft[{index}] must be an object")
            continue
        department_id = row.get("department_id")
        if not isinstance(department_id, str) or not department_id:
            errors.append(f"mapping_draft[{index}].department_id is missing")
            continue
        if department_id in seen:
            errors.append(f"duplicate department_id: {department_id}")
            continue
        seen.add(department_id)
        mapping_status = row.get("current_mapping_status")
        confirmation = row.get("founder_confirmation")
        is_candidate = isinstance(mapping_status, str) and mapping_status.startswith("CANDIDATE")
        is_uncovered = isinstance(mapping_status, str) and mapping_status.startswith("NOT_COVERED")
        if is_candidate:
            candidates += 1
        if is_uncovered:
            uncovered += 1
        if confirmation != "CONFIRMED_BY_FOUNDER" and row.get("confirmed_by_founder") is not True:
            pending_confirmation += 1
        details.append(
            {
                "department_id": department_id,
                "current_mapping_status": mapping_status,
                "founder_confirmation": confirmation,
                "proposed_agent_slug": (
                    row.get("proposed_minimal_assignment", {}).get("slug")
                    if isinstance(row.get("proposed_minimal_assignment"), dict)
                    else None
                ),
            }
        )

    for department_id in EXPECTED_DEPARTMENTS:
        if department_id not in seen:
            errors.append(f"missing department: {department_id}")

    return {
        "passed": False,
        "status": "NOT_READY",
        "errors": errors,
        "candidate_count": candidates,
        "uncovered_count": uncovered,
        "pending_confirmation_count": pending_confirmation,
        "expected_departments": len(EXPECTED_DEPARTMENTS),
        "departments": details,
    }


def _synthetic_confirmed() -> dict[str, Any]:
    assignment = {
        "strategy": ("ai-general-manager", "AI总经理"),
        "market_research": ("head-market-research", "市场研究部主管"),
        "content_marketing": ("head-content-marketing", "内容营销部主管"),
        "sales_customer_service": ("ai-general-manager", "AI总经理"),
        "product_rd": ("head-technology-automation", "技术部主管"),
        "operations": ("ai-general-manager", "AI总经理"),
        "finance": ("ai-general-manager", "AI总经理"),
        "hr_admin": ("ai-general-manager", "AI总经理"),
    }
    return {
        "schema_version": "aic001.s5.department_responsibility_mapping/1.0",
        "status": CONFIRMED_STATUS,
        "decision_reference": "SELF-TEST-ONLY",
        "departments": [
            {
                "department_id": department_id,
                "department_name": department_name,
                "responsible_agent_slug": assignment[department_id][0],
                "responsible_agent_name": assignment[department_id][1],
                "responsibility_scope": "SELF-TEST-ONLY synthetic scope",
                "confirmed_by_founder": True,
            }
            for department_id, department_name in EXPECTED_DEPARTMENTS.items()
        ],
    }


def run_self_test() -> dict[str, Any]:
    agents = set(SEED_AGENT_SLUGS)
    tests: list[dict[str, Any]] = []

    def record(name: str, expected_pass: bool, result: dict[str, Any]) -> None:
        ok = bool(result.get("passed")) is expected_pass
        tests.append(
            {
                "name": name,
                "expected_passed": expected_pass,
                "actual_passed": bool(result.get("passed")),
                "ok": ok,
            }
        )

    record(
        "confirmed_8_of_8_with_known_agents",
        True,
        validate_confirmed(_synthetic_confirmed(), agents),
    )

    missing = _synthetic_confirmed()
    missing["departments"] = missing["departments"][:-1]
    record("missing_one_department", False, validate_confirmed(missing, agents))

    unconfirmed = _synthetic_confirmed()
    unconfirmed["departments"][0]["confirmed_by_founder"] = False
    record("one_unconfirmed_row", False, validate_confirmed(unconfirmed, agents))

    no_scope = _synthetic_confirmed()
    no_scope["departments"][0]["responsibility_scope"] = " "
    record("empty_responsibility_scope", False, validate_confirmed(no_scope, agents))

    unknown_agent = _synthetic_confirmed()
    unknown_agent["departments"][0]["responsible_agent_slug"] = "unknown-agent"
    record("unknown_agent_with_available_list", False, validate_confirmed(unknown_agent, agents))

    pending_status = _synthetic_confirmed()
    pending_status["status"] = "PENDING"
    record("top_level_status_not_confirmed", False, validate_confirmed(pending_status, agents))

    draft = {
        "mapping_draft": [
            {
                "department_id": "strategy",
                "current_mapping_status": "CANDIDATE_ONLY_PENDING_FOUNDER_CONFIRMATION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "market_research",
                "current_mapping_status": "CANDIDATE_ONLY_PENDING_FOUNDER_CONFIRMATION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "content_marketing",
                "current_mapping_status": "CANDIDATE_ONLY_PENDING_FOUNDER_CONFIRMATION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "sales_customer_service",
                "current_mapping_status": "NOT_COVERED_PENDING_FOUNDER_DECISION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "product_rd",
                "current_mapping_status": "NOT_COVERED_PENDING_FOUNDER_DECISION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "operations",
                "current_mapping_status": "NOT_COVERED_PENDING_FOUNDER_DECISION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "finance",
                "current_mapping_status": "NOT_COVERED_PENDING_FOUNDER_DECISION",
                "founder_confirmation": "PENDING",
            },
            {
                "department_id": "hr_admin",
                "current_mapping_status": "NOT_COVERED_PENDING_FOUNDER_DECISION",
                "founder_confirmation": "PENDING",
            },
        ]
    }
    draft_report = report_draft(draft)
    ok = (
        draft_report.get("status") == "NOT_READY"
        and draft_report.get("candidate_count") == 3
        and draft_report.get("uncovered_count") == 5
        and draft_report.get("pending_confirmation_count") == 8
        and draft_report.get("passed") is False
    )
    tests.append(
        {
            "name": "draft_report_not_ready_3_candidates_5_uncovered_8_pending",
            "expected_status": "NOT_READY",
            "actual_status": draft_report.get("status"),
            "ok": ok,
        }
    )
    return {"passed": all(t["ok"] for t in tests), "tests": tests}


def build_output(
    mode: str,
    input_path: Path | None,
    result: dict[str, Any],
    available_agents_path: Path | None = None,
) -> dict[str, Any]:
    output = {
        "tool": "scripts/check_s5_department_mapping_v1.py",
        "tool_version": TOOL_VERSION,
        "mode": mode,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "read_only_offline": True,
        "network_accessed": False,
        "database_accessed": False,
        "result": result,
    }
    if input_path is not None:
        output["input_file"] = input_path.as_posix()
        output["input_sha256"] = file_sha256(input_path)
    if available_agents_path is not None:
        output["available_agents_file"] = available_agents_path.as_posix()
        output["available_agents_sha256"] = file_sha256(available_agents_path)
    return output


def emit(output: dict[str, Any], json_out: Path | None) -> None:
    text = json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True)
    print(text)
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(text + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mapping", type=Path, help="Founder-confirmed mapping JSON")
    group.add_argument("--draft-report", type=Path, help="Current planning draft JSON")
    group.add_argument("--self-test", action="store_true", help="Run built-in synthetic checks")
    parser.add_argument(
        "--available-agents", type=Path, help="Optional JSON list of known agent slugs"
    )
    parser.add_argument("--json-out", type=Path, help="Write output JSON to this file")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.self_test:
        result = run_self_test()
        output = build_output("self_test", None, result)
        emit(output, args.json_out)
        return 0 if result["passed"] else 1
    if args.mapping is not None:
        try:
            mapping = load_json(args.mapping)
            available = (
                normalize_available_agents(load_json(args.available_agents))
                if args.available_agents is not None
                else None
            )
        except (OSError, json.JSONDecodeError, CheckInputError) as exc:
            emit(
                build_output(
                    "confirmed_mapping", args.mapping, {"passed": False, "errors": [str(exc)]}
                ),
                args.json_out,
            )
            return 1
        result = validate_confirmed(mapping, available)
        output = build_output("confirmed_mapping", args.mapping, result, args.available_agents)
        emit(output, args.json_out)
        return 0 if result["passed"] else 1
    if args.draft_report is not None:
        try:
            draft = load_json(args.draft_report)
        except (OSError, json.JSONDecodeError) as exc:
            emit(
                build_output(
                    "draft_report",
                    args.draft_report,
                    {"passed": False, "status": "ERROR", "errors": [str(exc)]},
                ),
                args.json_out,
            )
            return 1
        result = report_draft(draft)
        output = build_output("draft_report", args.draft_report, result)
        emit(output, args.json_out)
        return 1

    print(
        "Choose --mapping, --draft-report or --self-test. Use --help for details.", file=sys.stderr
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
