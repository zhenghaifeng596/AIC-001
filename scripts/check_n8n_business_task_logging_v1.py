#!/usr/bin/env python3
"""Read-only n8n SQLite check for the WF01-WF04 copywriting business flow.

Verifies the workflow is active, saves execution data, uses Webhook 2.3 header
auth and bearer-credential HTTP nodes, has real success/failure executions with
execution_data, hides the consumed webhook auth header, and contains no
plaintext webhook token or member JWT in any SQLite text column.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import stat
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

WORKFLOW_NAME = "AIC-001 WF01-WF04 Copywriting Task Flow (Authenticated V1.0 Candidate)"
HIDDEN_MARKER = "**hidden**"


class CheckError(RuntimeError):
    """A read-only execution-logging check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def connect_read_only(path: Path) -> sqlite3.Connection:
    require(path.is_file(), "n8n database file does not exist")
    connection = sqlite3.connect(f"file:{quote(str(path.resolve()))}?mode=ro", uri=True)
    connection.execute("pragma query_only=on")
    return connection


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


def find_plaintext_token_locations(
    connection: sqlite3.Connection, token: str
) -> list[dict[str, Any]]:
    tables = [
        row[0]
        for row in connection.execute(
            "select name from sqlite_master where type = 'table' and name not like 'sqlite_%'"
        )
    ]
    locations: list[dict[str, Any]] = []
    for table in tables:
        columns = [(row[1], row[2]) for row in connection.execute(f'pragma table_info("{table}")')]
        for name, column_type in columns:
            type_name = (column_type or "").upper()
            if not any(token_type in type_name for token_type in ("CHAR", "TEXT", "CLOB")):
                continue
            try:
                count = connection.execute(
                    f'select count(*) from "{table}" where instr("{name}", ?) > 0',
                    (token,),
                ).fetchone()[0]
            except sqlite3.Error:
                continue
            if count:
                locations.append({"table": table, "column": name, "row_count": count})
    return locations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--workflow-name", default=WORKFLOW_NAME)
    parser.add_argument("--webhook-token-file", required=True)
    parser.add_argument("--api-token-file", required=True)
    parser.add_argument("--minimum-executions", type=int, default=2)
    args = parser.parse_args()

    try:
        webhook_token, warnings = read_token(args.webhook_token_file, "webhook token")
        api_token, api_warnings = read_token(args.api_token_file, "API token")
        warnings.extend(api_warnings)
        connection = connect_read_only(Path(args.database))
        try:
            workflows = connection.execute(
                "select id, name, active, nodes, settings from workflow_entity where name = ?",
                (args.workflow_name,),
            ).fetchall()
            require(len(workflows) == 1, "workflow name did not resolve to one record")
            workflow_id, resolved_name, active, raw_nodes, raw_settings = workflows[0]
            nodes = json.loads(raw_nodes)
            settings = json.loads(raw_settings) if raw_settings else {}
            require(active == 1, "business workflow is not active")
            webhook_nodes = [node for node in nodes if node.get("type") == "n8n-nodes-base.webhook"]
            require(len(webhook_nodes) == 1, "expected exactly one Webhook node")
            webhook = webhook_nodes[0]
            require(
                float(webhook.get("typeVersion", 0)) >= 2.3,
                "Webhook node typeVersion is older than 2.3",
            )
            require(
                webhook.get("parameters", {}).get("authentication") == "headerAuth",
                "Webhook authentication is not headerAuth",
            )
            require(
                settings.get("saveDataSuccessExecution") == "all",
                "successful execution data is not saved",
            )
            require(
                settings.get("saveDataErrorExecution") == "all",
                "error execution data is not saved",
            )
            http_nodes = [
                node for node in nodes if node.get("type") == "n8n-nodes-base.httpRequest"
            ]
            require(len(http_nodes) == 3, "expected exactly three business HTTP nodes")
            for node in http_nodes:
                params = node.get("parameters", {})
                require(
                    params.get("authentication") == "genericCredentialType"
                    and params.get("genericAuthType") == "httpBearerAuth",
                    f"HTTP node {node.get('name')} does not use generic httpBearerAuth",
                )
                require(
                    "httpBearerAuth" in node.get("credentials", {}),
                    f"HTTP node {node.get('name')} has no httpBearerAuth credential reference",
                )
                require(
                    not params.get("headerParameters", {}).get("parameters"),
                    f"HTTP node {node.get('name')} contains literal headers",
                )

            executions = connection.execute(
                "select id, workflowId, status, mode, startedAt, stoppedAt, finished "
                "from execution_entity where workflowId = ? order by id desc",
                (workflow_id,),
            ).fetchall()
            execution_rows = [
                {
                    "id": row[0],
                    "workflowId": row[1],
                    "status": row[2],
                    "mode": row[3],
                    "startedAt": row[4],
                    "stoppedAt": row[5],
                    "finished": row[6],
                }
                for row in executions
            ]
            require(
                len(execution_rows) >= args.minimum_executions,
                f"only {len(execution_rows)} execution rows found; "
                f"{args.minimum_executions} required",
            )
            require(
                all(row["status"] == "success" for row in execution_rows),
                "business flow executions are not all in n8n success state",
            )
            execution_ids = [row["id"] for row in execution_rows]
            placeholders = ",".join("?" for _ in execution_ids)
            execution_data_rows = connection.execute(
                f"select count(*) from execution_data where executionId in ({placeholders})",
                execution_ids,
            ).fetchone()[0]
            hidden_rows = connection.execute(
                f"select count(*) from execution_data where executionId in ({placeholders}) "
                "and instr(data, ?) > 0",
                (*execution_ids, HIDDEN_MARKER),
            ).fetchone()[0]
            require(
                execution_data_rows >= args.minimum_executions,
                "execution_data rows are missing for the expected executions",
            )
            require(
                hidden_rows >= args.minimum_executions,
                "the consumed-auth header hidden marker is missing from execution data",
            )
            webhook_locations = find_plaintext_token_locations(connection, webhook_token)
            api_locations = find_plaintext_token_locations(connection, api_token)
            require(not webhook_locations, "plaintext webhook token remains in n8n SQLite")
            require(not api_locations, "plaintext API JWT remains in n8n SQLite")
            result = {
                "database": str(Path(args.database)),
                "workflow": {
                    "id": workflow_id,
                    "name": resolved_name,
                    "active": bool(active),
                    "webhook_type_version": webhook.get("typeVersion"),
                    "webhook_authentication": webhook.get("parameters", {}).get("authentication"),
                    "http_node_count": len(http_nodes),
                    "http_node_auth_types": [
                        {
                            "name": node.get("name"),
                            "authentication": node.get("parameters", {}).get("authentication"),
                            "generic_auth_type": node.get("parameters", {}).get("genericAuthType"),
                        }
                        for node in http_nodes
                    ],
                    "settings": settings,
                },
                "execution_count": len(execution_rows),
                "execution_data_rows": execution_data_rows,
                "execution_data_rows_with_hidden_auth_marker": hidden_rows,
                "executions": execution_rows,
                "plaintext_webhook_token_text_locations": webhook_locations,
                "plaintext_api_token_text_locations": api_locations,
                "hidden_auth_marker": HIDDEN_MARKER,
                "warnings": warnings,
                "passed": True,
            }
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        finally:
            connection.close()
    except (CheckError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
