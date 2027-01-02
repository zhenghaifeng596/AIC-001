#!/usr/bin/env python3
"""Read-only n8n SQLite check for AIC-001 S3 WF10 V2.2 auditable logging.

Verifies that the selected workflow:
1. is active and uses a Webhook node typeVersion >= 2.3 with headerAuth;
2. saves execution history (success and error) for audit;
3. has real execution rows and execution_data;
4. stores the consumed authentication header as **hidden**;
5. has no plaintext copy of the temporary token in any SQLite text column.

The n8n database is opened read-only. The token is read from a file and is
never printed.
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

WORKFLOW_NAME = "AIC-001 WF10 Runtime Health Report (Authenticated V2.2 Auditable)"
HIDDEN_MARKER = "**hidden**"


class CheckError(RuntimeError):
    """A read-only execution-logging check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def connect_read_only(path: Path) -> sqlite3.Connection:
    require(path.is_file(), "n8n database file does not exist")
    connection = sqlite3.connect(
        f"file:{quote(str(path.resolve()))}?mode=ro",
        uri=True,
    )
    connection.execute("pragma query_only=on")
    return connection


def read_token(path: str) -> tuple[str, list[str]]:
    token_path = Path(path).expanduser()
    try:
        token = token_path.read_text(encoding="utf-8").strip()
        mode = stat.S_IMODE(token_path.stat().st_mode)
    except OSError as exc:
        raise CheckError(f"cannot read token file: {type(exc).__name__}") from exc
    require(bool(token), "token file is empty")
    warnings: list[str] = []
    if mode & 0o077:
        warnings.append("token file is accessible by group/other; chmod 600 recommended")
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
    parser.add_argument(
        "--database",
        default="/tmp/aic001-n8n-run/user/.n8n/database.sqlite",
    )
    parser.add_argument("--workflow-name", default=WORKFLOW_NAME)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--minimum-executions", type=int, default=1)
    parser.add_argument("--expected-status")
    args = parser.parse_args()

    try:
        token, warnings = read_token(args.token_file)
        connection = connect_read_only(Path(args.database))
        try:
            workflows = connection.execute(
                "select id, name, active, nodes, settings from workflow_entity where name = ?",
                (args.workflow_name,),
            ).fetchall()
            require(len(workflows) == 1, "workflow name did not resolve to one record")
            workflow_id, workflow_name, active, raw_nodes, raw_settings = workflows[0]
            try:
                nodes = json.loads(raw_nodes)
                settings = json.loads(raw_settings) if raw_settings else {}
            except json.JSONDecodeError as exc:
                raise CheckError("workflow nodes or settings are not valid JSON") from exc
            require(active == 1, "auditable workflow is not active")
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
            if args.expected_status:
                require(
                    any(row["status"] == args.expected_status for row in execution_rows),
                    f"no execution with status {args.expected_status}",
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

            token_locations = find_plaintext_token_locations(connection, token)
            require(
                not token_locations,
                "plaintext temporary token remains in n8n SQLite",
            )
            result = {
                "database": str(Path(args.database)),
                "workflow": {
                    "id": workflow_id,
                    "name": workflow_name,
                    "active": bool(active),
                    "webhook_type_version": webhook.get("typeVersion"),
                    "webhook_authentication": webhook.get("parameters", {}).get("authentication"),
                    "settings": settings,
                },
                "execution_count": len(execution_rows),
                "execution_data_rows": execution_data_rows,
                "execution_data_rows_with_hidden_auth_marker": hidden_rows,
                "expected_status": args.expected_status,
                "executions": execution_rows,
                "plaintext_token_text_locations": token_locations,
                "hidden_auth_marker": HIDDEN_MARKER,
                "warnings": warnings,
                "passed": True,
            }
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        finally:
            connection.close()
    except (CheckError, sqlite3.Error) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
