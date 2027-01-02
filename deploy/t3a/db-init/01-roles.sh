#!/bin/sh
set -eu

# This script runs only for the newly initialized T3-A PostgreSQL container.
# It never connects to the existing 55433 database. Passwords are read from
# Docker secret files and passed to psql as environment-backed variables, not
# as command-line arguments. SQL diagnostics are suppressed on failure so a
# failing statement cannot echo password literals into Docker logs.

export T3A_MIGRATOR_PASSWORD="$(cat /run/secrets/t3a_migrator_password)"
export T3A_APP_PASSWORD="$(cat /run/secrets/t3a_app_password)"
export T3A_BACKUP_PASSWORD="$(cat /run/secrets/t3a_backup_password)"

if ! psql --username "$POSTGRES_USER" --dbname postgres --no-psqlrc \
    --set ON_ERROR_STOP=on >/tmp/t3a-db-init.out 2>/tmp/t3a-db-init.err <<'SQL'
\getenv migrator_password T3A_MIGRATOR_PASSWORD
\getenv app_password T3A_APP_PASSWORD
\getenv backup_password T3A_BACKUP_PASSWORD

-- Use psql's literal-safe quoting through format() and \gexec rather than
-- inline role DDL with a psql variable. This keeps secrets out of command-line
-- arguments and SQL diagnostics while avoiding a secret-scanner false positive.
SELECT format(
    'CREATE ROLE t3a_migrator LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
    :'migrator_password'
)
\gexec
SELECT format(
    'CREATE ROLE t3a_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION',
    :'app_password'
)
\gexec
SELECT format(
    'CREATE ROLE t3a_backup LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT NOREPLICATION',
    :'backup_password'
)
\gexec

GRANT pg_read_all_data TO t3a_backup;
ALTER DATABASE t3a OWNER TO t3a_migrator;
REVOKE ALL ON DATABASE t3a FROM PUBLIC;
REVOKE TEMP ON DATABASE t3a FROM PUBLIC;
GRANT CONNECT ON DATABASE t3a TO t3a_migrator, t3a_app, t3a_backup;

\connect t3a
ALTER SCHEMA public OWNER TO t3a_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO t3a_app, t3a_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE t3a_migrator IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO t3a_app;
ALTER DEFAULT PRIVILEGES FOR ROLE t3a_migrator IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO t3a_app;
ALTER DEFAULT PRIVILEGES FOR ROLE t3a_migrator IN SCHEMA public
    GRANT EXECUTE ON FUNCTIONS TO t3a_app;
SQL
then
    echo "T3A database role initialization failed; SQL diagnostics suppressed to avoid credential leakage." >&2
    rm -f /tmp/t3a-db-init.out /tmp/t3a-db-init.err
    exit 1
fi

rm -f /tmp/t3a-db-init.out /tmp/t3a-db-init.err
unset T3A_MIGRATOR_PASSWORD T3A_APP_PASSWORD T3A_BACKUP_PASSWORD
echo "T3A database roles and least-privilege grants initialized"
