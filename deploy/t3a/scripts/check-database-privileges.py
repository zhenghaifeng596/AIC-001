#!/usr/bin/env python3
"""Verify T3-A database role/privilege invariants on the new isolated DB.

This script intentionally runs only `psql` inside the new T3-A db container via
the T3-A Compose wrapper. It never accepts or examines the existing 55433
database URL. It prints no secret values.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE = REPO_ROOT / "deploy" / "t3a" / "scripts" / "compose.sh"
RUNTIME_DIR = os.environ.get("T3A_RUNTIME_DIR", str(Path.home() / "AIC001-T3A-Runtime-20270102"))
ENV = os.environ.copy()
ENV["T3A_RUNTIME_DIR"] = RUNTIME_DIR


class CheckError(RuntimeError):
    pass


def run(
    args: list[str],
    *,
    check: bool = True,
    timeout: int = 60,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        args,
        env=ENV,
        text=True,
        input=input_text,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if check and completed.returncode != 0:
        raise CheckError(
            f"command failed ({completed.returncode}): {Path(args[0]).name}"
            + (f" ({args[1]})" if len(args) > 1 else "")
        )
    return completed


def compose(*args: str, timeout: int = 60, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run([str(COMPOSE), *args], timeout=timeout, check=check)


def psql(sql: str, *, tuples: bool = True, check: bool = True) -> subprocess.CompletedProcess[str]:
    args = [
        "exec",
        "-T",
        "db",
        "psql",
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "t3a_admin",
        "-d",
        "t3a",
    ]
    if tuples:
        args.extend(["-At", "-F", "|"])
    args.extend(["-c", sql])
    return compose(*args, check=check)


def query(sql: str) -> list[list[str]]:
    completed = psql(sql)
    rows = []
    for line in completed.stdout.splitlines():
        if line != "":
            rows.append(line.split("|"))
    return rows


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def api_runtime_connection() -> dict[str, Any]:
    code = (
        "import json, pathlib, psycopg\n"
        "dsn = pathlib.Path('/run/secrets/database_url_app').read_text().strip()\n"
        "dsn = dsn.replace('postgresql+psycopg://', 'postgresql://', 1)\n"
        "with psycopg.connect(dsn) as conn:\n"
        "    with conn.cursor() as cur:\n"
        "        cur.execute('SELECT current_user, current_database(), "
        "(SELECT rolsuper FROM pg_roles WHERE rolname=current_user), "
        "(SELECT rolcreatedb FROM pg_roles WHERE rolname=current_user), "
        "(SELECT rolcreaterole FROM pg_roles WHERE rolname=current_user)')\n"
        "        row = cur.fetchone()\n"
        "    with conn.cursor() as cur:\n"
        "        cur.execute('SELECT count(*) FROM public.tasks')\n"
        "        task_count = cur.fetchone()[0]\n"
        "print(json.dumps({'current_user': row[0], 'database': row[1], "
        "'superuser': row[2], 'createdb': row[3], 'createrole': row[4], "
        "'synthetic_task_count': task_count}))\n"
    )
    completed = compose("exec", "-T", "api", "python", "-c", code)
    return json.loads(completed.stdout.strip().splitlines()[-1])


def main() -> int:
    pre_api = "--pre-api" in sys.argv[1:]
    checks: dict[str, Any] = {}
    version = query("SELECT version()")[0][0]
    checks["postgres_version"] = version.split(" on ")[0]
    assert_true("PostgreSQL 18." in version, "unexpected PostgreSQL major version")

    alembic = query("SELECT version_num FROM public.alembic_version")[0][0]
    checks["alembic_version"] = alembic
    assert_true(alembic == "20261229_0003", f"unexpected Alembic version: {alembic}")

    database_owner = query("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname='t3a'")[
        0
    ][0]
    schema_owner = query(
        "SELECT r.rolname FROM pg_namespace n JOIN pg_roles r ON r.oid=n.nspowner "
        "WHERE n.nspname='public'"
    )[0][0]
    checks["database_owner"] = database_owner
    checks["public_schema_owner"] = schema_owner
    assert_true(database_owner == "t3a_migrator", "database owner is not t3a_migrator")
    assert_true(schema_owner == "t3a_migrator", "public schema owner is not t3a_migrator")

    table_count = int(
        query(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema='public' AND table_type='BASE TABLE'"
        )[0][0]
    )
    checks["public_base_table_count"] = table_count
    assert_true(table_count == 38, f"expected 38 tables, got {table_count}")
    expected_application_tables = 37
    checks["application_table_count"] = expected_application_tables

    owners = query(
        "SELECT tableowner, count(*) FROM pg_tables "
        "WHERE schemaname='public' GROUP BY tableowner ORDER BY tableowner"
    )
    checks["public_table_owners"] = [
        {"owner": owner, "tables": int(count)} for owner, count in owners
    ]
    assert_true(owners == [["t3a_migrator", "38"]], f"unexpected table owners: {owners}")

    roles = query(
        "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolcanlogin, rolinherit "
        "FROM pg_roles WHERE rolname IN ('t3a_migrator','t3a_app','t3a_backup') "
        "ORDER BY rolname"
    )
    checks["roles"] = [
        {
            "name": row[0],
            "superuser": row[1],
            "createdb": row[2],
            "createrole": row[3],
            "canlogin": row[4],
            "inherit": row[5],
        }
        for row in roles
    ]
    assert_true(len(roles) == 3, "expected exactly three T3-A DB roles")
    by_name = {row[0]: row[1:] for row in roles}
    for name in ("t3a_migrator", "t3a_app", "t3a_backup"):
        assert_true(by_name[name][:4] == ["f", "f", "f", "t"], f"{name} role attributes are unsafe")
    assert_true(by_name["t3a_app"][4] == "f", "t3a_app must not inherit privileges")
    assert_true(by_name["t3a_migrator"][4] == "f", "t3a_migrator should be NOINHERIT")
    assert_true(by_name["t3a_backup"][4] == "t", "t3a_backup needs INHERIT for pg_read_all_data")

    memberships = query(
        "SELECT r.rolname, g.rolname FROM pg_auth_members am "
        "JOIN pg_roles r ON r.oid=am.member JOIN pg_roles g ON g.oid=am.roleid "
        "WHERE r.rolname LIKE 't3a_%' ORDER BY r.rolname, g.rolname"
    )
    checks["role_memberships"] = [
        {"member": member, "granted": granted} for member, granted in memberships
    ]
    assert_true(
        memberships == [["t3a_backup", "pg_read_all_data"]],
        f"unexpected T3-A DB role memberships: {memberships}",
    )

    privileges = query(
        "SELECT "
        "has_database_privilege('t3a_app','t3a','CONNECT'),"
        "has_database_privilege('t3a_app','t3a','CREATE'),"
        "has_database_privilege('t3a_app','t3a','TEMP'),"
        "has_schema_privilege('t3a_app','public','USAGE'),"
        "has_schema_privilege('t3a_app','public','CREATE'),"
        "has_table_privilege('t3a_app','public.tasks','SELECT'),"
        "has_table_privilege('t3a_app','public.tasks','INSERT'),"
        "has_table_privilege('t3a_app','public.tasks','UPDATE'),"
        "has_table_privilege('t3a_app','public.tasks','DELETE'),"
        "has_table_privilege('t3a_app','public.tasks','TRUNCATE'),"
        "has_table_privilege('t3a_backup','public.tasks','SELECT'),"
        "has_table_privilege('t3a_backup','public.tasks','INSERT')"
    )[0]
    checks["privilege_matrix"] = {
        "app_connect": privileges[0],
        "app_database_create": privileges[1],
        "app_database_temp": privileges[2],
        "app_schema_usage": privileges[3],
        "app_schema_create": privileges[4],
        "app_task_select": privileges[5],
        "app_task_insert": privileges[6],
        "app_task_update": privileges[7],
        "app_task_delete": privileges[8],
        "app_task_truncate": privileges[9],
        "backup_task_select": privileges[10],
        "backup_task_insert": privileges[11],
    }
    assert_true(
        privileges == ["t", "f", "f", "t", "f", "t", "t", "t", "t", "f", "t", "f"],
        f"unexpected privilege matrix: {privileges}",
    )

    hba = query(
        "SELECT type, coalesce(array_to_string(database,','),''), "
        "coalesce(array_to_string(user_name,','),''), "
        "coalesce(address,''), auth_method FROM pg_hba_file_rules ORDER BY line_number"
    )
    checks["pg_hba_rules"] = [
        {"type": row[0], "database": row[1], "user": row[2], "address": row[3], "auth": row[4]}
        for row in hba
    ]
    host_rules = [row for row in hba if row[0] in {"host", "hostssl", "hostnossl"}]
    assert_true(host_rules, "no host HBA rules found")
    assert_true(
        all(row[4] == "scram-sha-256" for row in host_rules), "remote HBA has non-scram rule"
    )
    assert_true(
        any(row[:3] == ["host", "all", "all"] for row in host_rules),
        "no all-database/all-user host HBA rule found for the isolated network",
    )

    platform_role_count = int(
        query("SELECT count(*) FROM pg_roles WHERE rolname='tech-platform-operations'")[0][0]
    )
    checks["unapproved_platform_db_role_count"] = platform_role_count
    assert_true(platform_role_count == 0, "unapproved platform DB role exists")

    # Negative DDL tests execute as t3a_app inside explicit transactions. They
    # must fail; the transaction rollback also protects the test if a future
    # regression grants DDL.
    negative_sql = (
        "BEGIN; SET LOCAL ROLE t3a_app; "
        "CREATE TABLE public.t3a_app_ddl_probe (id integer); "
        "ROLLBACK;"
    )
    create_table = psql(negative_sql, check=False)
    assert_true(create_table.returncode != 0, "t3a_app was able to create a table")
    alter_table = psql(
        "BEGIN; SET LOCAL ROLE t3a_app; "
        "ALTER TABLE public.tasks ADD COLUMN t3a_app_ddl_probe_bypass text; "
        "ROLLBACK;",
        check=False,
    )
    assert_true(alter_table.returncode != 0, "t3a_app was able to alter a table")
    temp_table = psql(
        "BEGIN; SET LOCAL ROLE t3a_app; "
        "CREATE TEMP TABLE t3a_app_temp_probe (id integer); ROLLBACK;",
        check=False,
    )
    assert_true(temp_table.returncode != 0, "t3a_app was able to create a temporary table")
    create_role = psql(
        "BEGIN; SET LOCAL ROLE t3a_app; CREATE ROLE t3a_app_role_probe; ROLLBACK;",
        check=False,
    )
    assert_true(create_role.returncode != 0, "t3a_app was able to create a role")
    checks["negative_ddl_checks"] = {
        "create_table_denied": create_table.returncode != 0,
        "alter_table_denied": alter_table.returncode != 0,
        "create_temp_table_denied": temp_table.returncode != 0,
        "create_role_denied": create_role.returncode != 0,
    }

    if pre_api:
        checks["api_runtime_connection"] = "not_checked_until_api_started"
    else:
        runtime = api_runtime_connection()
        checks["api_runtime_connection"] = runtime
        assert_true(runtime["current_user"] == "t3a_app", "API is not connected as t3a_app")
        assert_true(runtime["database"] == "t3a", "API is connected to the wrong database")
        assert_true(
            runtime["superuser"] is False
            and runtime["createdb"] is False
            and runtime["createrole"] is False,
            "API runtime role is over-privileged",
        )
        assert_true(runtime["synthetic_task_count"] >= 3, "synthetic tasks are not present")

    print(
        json.dumps(
            {
                "event": "t3a_database_privilege_check_completed",
                "result": "PASS",
                "checks": checks,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CheckError as exc:
        print(
            json.dumps(
                {
                    "event": "t3a_database_privilege_check_failed",
                    "error": str(exc),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None
