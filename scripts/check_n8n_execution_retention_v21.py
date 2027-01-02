#!/usr/bin/env python3
"""Read-only n8n SQLite check for AIC-001 S3 WF10 V2.1 hardened retention.

The script verifies that the isolated n8n workflow has all execution-data saving
settings disabled and that no execution rows or plaintext temporary token remain
for it. It opens the n8n SQLite database in read-only mode, never changes it,
and never prints the token value.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import stat
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

EXPECTED_SETTINGS = {
    "saveDataSuccessExecution": "none",
    "saveDataErrorExecution": "none",
    "saveManualExecutions": False,
    "saveExecutionProgress": False,
}
WORKFLOW_NAME = "AIC-001 WF10 Runtime Health Report (Authenticated V2.1 Hardened)"


class CheckError(RuntimeError):
    """A read-only retention check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def connect_read_only(path: Path) -> sqlite3.Connection:
    require(path.is_file(), "n8n database file does not exist")
    uri = f"file:{quote(str(path.resolve()))}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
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
    parser.add_argument(
        "--require-prune-disabled",
        action="store_true",
        help="also require EXECUTIONS_DATA_PRUNE=false in the calling environment",
    )
    args = parser.parse_args()

    try:
        token, warnings = read_token(args.token_file)
        if args.require_prune_disabled:
            require(
                os.environ.get("EXECUTIONS_DATA_PRUNE") == "false",
                "EXECUTIONS_DATA_PRUNE is not false in the check environment",
            )
        connection = connect_read_only(Path(args.database))
        try:
            workflows = connection.execute(
                "select id, name, active, settings from workflow_entity where name = ?",
                (args.workflow_name,),
            ).fetchall()
            require(len(workflows) == 1, "workflow name did not resolve to one record")
            workflow_id, workflow_name, active, raw_settings = workflows[0]
            try:
                settings = json.loads(raw_settings) if raw_settings else {}
            except json.JSONDecodeError as exc:
                raise CheckError("workflow settings are not valid JSON") from exc
            for key, expected in EXPECTED_SETTINGS.items():
                require(
                    settings.get(key) == expected,
                    f"workflow setting {key} is not the hardened value",
                )
            require(active == 1, "hardened workflow is not active")

            execution_entity_rows = connection.execute(
                "select count(*) from execution_entity where workflowId = ?",
                (workflow_id,),
            ).fetchone()[0]
            execution_data_rows = connection.execute(
                "select count(*) from execution_data d "
                "join execution_entity e on e.id = d.executionId "
                "where e.workflowId = ?",
                (workflow_id,),
            ).fetchone()[0]
            token_locations = find_plaintext_token_locations(connection, token)
            require(
                execution_entity_rows == 0,
                f"workflow still has {execution_entity_rows} execution rows",
            )
            require(
                execution_data_rows == 0,
                f"workflow still has {execution_data_rows} execution_data rows",
            )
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
                    "settings": settings,
                    "hardened_settings_ok": True,
                },
                "execution_entity_rows_for_workflow": execution_entity_rows,
                "execution_data_rows_for_workflow": execution_data_rows,
                "plaintext_token_text_locations": token_locations,
                "EXECUTIONS_DATA_PRUNE": os.environ.get("EXECUTIONS_DATA_PRUNE"),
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
