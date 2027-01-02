# AIC-001 T3-A isolated staging stack

This directory is the complete, self-contained T3-A deployment asset. It is
**local staging only**: it uses a local CA, synthetic data, loopback ports,
no live model calls and no cloud resources. It is not production and is not an
off-site disaster-recovery environment. The delivered environment is stopped;
its named volumes, encrypted backups and runtime secrets are retained.

The implementation and evidence live under
`docs/review/AIC001_TECH_CENTER_T3A_IMPLEMENTATION_01_20270102/`.

## Safety boundaries

- Only the new project `aic001-t3a` is managed here. Never pass the existing
  `aic001-minimal` project, port 8000 API or port 55433 database to these
  scripts.
- Runtime secrets live outside the repository under
  `$HOME/AIC001-T3A-Runtime-20270102` by default. Never print, commit or copy
  them into logs. `T3A_RUNTIME_DIR` may point to another private directory.
- The stack uses no Docker socket, host namespaces, privileged containers or
  live model credentials. T2 runtime/tools/approvals/worker and n8n remain
  disabled.
- New isolated database roles (`t3a_app`, `t3a_migrator`, `t3a_backup`) are
  created only inside the new T3-A PostgreSQL container.
- Only Edge publishes ports and only on `127.0.0.1`: `8080` (HTTP redirect and
  health) and `8443` (HTTPS). API/PostgreSQL/monitoring are internal-only.
- Edge applies a default-deny OUTPUT firewall before dropping from its short
  root initialization step to the unprivileged `nginx` user. Only Edge has the
  restricted `NET_ADMIN`, `SETUID`, `SETGID` capabilities; all other services
  drop all capabilities. Internet access and access to host services have been
  verified as blocked from the running Edge.

## Prerequisites

- Docker Desktop Linux container environment with Compose.
- The base images pinned in the Dockerfiles/Compose file available locally.
- `openssl` and Python 3 on the host for provisioning, seeding and restore
  drill orchestration.
- A free local loopback port 8080 and 8443.

## First-time provisioning

Run these commands from the repository root, with `T3A_RUNTIME_DIR` either
unset (default) or set to an empty private path:

```sh
export T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
deploy/t3a/scripts/provision-runtime.sh
deploy/t3a/scripts/compose.sh config --quiet
deploy/t3a/scripts/compose.sh build
deploy/t3a/scripts/compose.sh up --no-start
deploy/t3a/scripts/check-isolation.sh
```

`provision-runtime.sh` is fail-closed. A fresh runtime gets independent
secrets and a 90-day local server certificate signed by a T3-A-only local CA;
an already provisioned runtime returns `T3A_RUNTIME_ALREADY_PROVISIONED`
without changing values. It never prints secret values.
The CA private key is not mounted into any container.

## Start, stop and inspect

```sh
deploy/t3a/scripts/compose.sh up -d --no-build
deploy/t3a/scripts/compose.sh ps
deploy/t3a/scripts/compose.sh logs --no-color --tail 200 api edge
deploy/t3a/scripts/compose.sh down
```

`down` preserves named volumes. Do not use `down -v` unless you have first
followed the T3-A cleanup checklist and confirmed it targets only
`aic001-t3a`. This stack uses a maintenance-style start, not a zero-downtime
production release.

Health checks:

```sh
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/api/v1/health/ready
curl --cacert "$T3A_RUNTIME_DIR/secrets/tls_ca_cert" \
  https://127.0.0.1:8443/healthz
```

Do not install the T3-A CA into the macOS system trust store. Use `--cacert`
or an explicitly scoped browser profile. API documentation is deliberately
not exposed by Edge.

## Synthetic data

After the stack is healthy:

```sh
python3 deploy/t3a/scripts/seed-synthetic.py
```

The seed is idempotent, uses the RFC 2606 documentation domain `example.com` and prints only
counts, never the synthetic password or JWT. T2 approvals remain unavailable
because `T2_RUNTIME_ENABLED=false`.

## Backups and restore drills

The backup service writes encrypted full logical backups into the dedicated
runtime `backups/` directory, with an independent HMAC key and an explicit
manifest/fingerprint. Backups use:

- `pg_dump --format=custom --no-owner --no-privileges`;
- AES-256-CBC with PBKDF2-HMAC-SHA256 (200,000 iterations);
- HMAC-SHA256 over ciphertext with a separate key (encrypt-then-MAC);
- plaintext/ciphertext SHA-256, `pg_restore --list`, and per-table data
  fingerprints.

On-demand backup:

```sh
deploy/t3a/scripts/compose.sh exec -T backup \
  python3 /opt/t3a/backup_restore.py backup-once
```

A real restore drill into a fresh restore-db container, fresh volume and fresh
internal network:

```sh
deploy/t3a/scripts/restore-drill.sh
```

The restore target only accepts a database named `t3a_restore*` and refuses a
non-empty target. The restore project is removed with `down -v` only after
the restore report passes all fingerprint/HMAC/checksum checks. The maintainer
stays responsible for reviewing the durable restore-drill JSON under
`$T3A_RUNTIME_DIR`.

The dedicated `backups/` directory is a local independent storage location,
**not off-site backup**. Production needs object storage/KMS/PITR approval;
see the T3-A risks and limitations report.

## Monitoring, logs and alerts

Prometheus scrapes the internal exporter. Alertmanager sends to an independent
local `alert-sink` webhook; external email/IM/SMS channels are not configured
and require T3-APR-07. Docker `json-file` logging with `max-size=10m` and
`max-file=3` centralizes and rotates logs on the host. There is no log or
monitoring port published by Edge. Use local Docker access to inspect logs.

Prometheus and Alertmanager are internal-only. Use
`deploy/t3a/scripts/compose.sh exec -T ...` for inspection or follow the
runbook. Do not build a public tunnel.

## Tests

```sh
deploy/t3a/scripts/compose.sh config --quiet
deploy/t3a/scripts/check-isolation.sh
python3 -m pytest backend/tests/test_t3a_runtime_support.py deploy/t3a/tests -q
python3 deploy/t3a/scripts/check-database-privileges.py
python3 deploy/t3a/scripts/runtime-acceptance.py
deploy/t3a/scripts/restore-drill.sh
```

`runtime-acceptance.py` is destructive only to T3-A (it stops/restarts T3-A
services and builds a bad Edge test image to verify rollback). Do not run it
against existing services or production. The complete acceptance script and commands are documented in
`AIC001_TECH_CENTER_T3A_TEST_REPORT_AND_UNRESOLVED_ITEMS_20270102.md` and the
operations runbook under the implementation review directory.
