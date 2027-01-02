#!/bin/sh
# Run a real restore drill into a brand-new, isolated Compose project.
#
# The target is always a fresh restore-db container, fresh volume and fresh
# internal network. The main T3-A database and the existing 55433 database are
# never passed to this script.
set -eu

umask 077

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
T3A_DIR="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$T3A_DIR/../.." && pwd)"
T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
COMPOSE_FILE="$T3A_DIR/compose.restore.yaml"
BACKUP_DIR="$T3A_RUNTIME_DIR/backups"

export T3A_RUNTIME_DIR

if [ ! -f "$T3A_RUNTIME_DIR/.provisioned" ]; then
  echo "T3A runtime is not provisioned." >&2
  exit 1
fi

if [ "$#" -gt 1 ]; then
  echo "Usage: restore-drill.sh [backup-id]" >&2
  exit 2
fi

BACKUP_ID="${1:-}"
if [ -z "$BACKUP_ID" ]; then
  LATEST_MANIFEST="$(ls -1 "$BACKUP_DIR"/t3a_backup_*.manifest.json 2>/dev/null | sort | tail -1 || true)"
  if [ -z "$LATEST_MANIFEST" ]; then
    echo "No T3-A backup manifest found under the dedicated backup directory." >&2
    exit 1
  fi
  BACKUP_ID="$(basename "$LATEST_MANIFEST" .manifest.json)"
  BACKUP_ID="${BACKUP_ID#t3a_backup_}"
fi
case "$BACKUP_ID" in
  ''|*[!0-9A-Za-z]*)
    echo "Invalid backup id." >&2
    exit 2
    ;;
esac
if [ ! -f "$BACKUP_DIR/t3a_backup_${BACKUP_ID}.manifest.json" ] ||
   [ ! -f "$BACKUP_DIR/t3a_backup_${BACKUP_ID}.dump.enc" ] ||
   [ ! -f "$BACKUP_DIR/t3a_backup_${BACKUP_ID}.data-fingerprint.tsv" ]; then
  echo "The requested T3-A backup set is incomplete." >&2
  exit 1
fi

PROJECT="aic001-t3a-restore-$(date -u '+%Y%m%d-%H%M%S')-$$"
case "$PROJECT" in
  aic001-t3a-restore-*) ;;
  *)
    echo "Refusing unexpected restore project name." >&2
    exit 1
    ;;
esac

export T3A_RESTORE_BACKUP_ID="$BACKUP_ID"

if docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --quiet | grep -q .; then
  echo "A container with the generated restore project name already exists." >&2
  exit 1
fi

START_EPOCH="$(python3 -c 'import time; print(time.time())')"
OUTPUT_FILE="$T3A_RUNTIME_DIR/restore-drill-${PROJECT}.stdout.log"
STDERR_FILE="$T3A_RUNTIME_DIR/restore-drill-${PROJECT}.stderr.log"
REPORT_FILE="$T3A_RUNTIME_DIR/restore-drill-${PROJECT}.json"

echo "RESTORE_PROJECT=$PROJECT"
echo "RESTORE_SOURCE_BACKUP=$BACKUP_ID"
echo "RESTORE_TARGET=fresh restore-db container, fresh volume, fresh internal network"

echo "STEP 1/3: start fresh restore-db"
docker compose --project-name "$PROJECT" --file "$COMPOSE_FILE" up -d --no-build restore-db

i=0
HEALTHY=0
while [ "$i" -lt 60 ]; do
  CID="$(docker compose --project-name "$PROJECT" --file "$COMPOSE_FILE" ps -q restore-db)"
  if [ -n "$CID" ]; then
    STATUS="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$CID")"
    if [ "$STATUS" = "healthy" ]; then
      HEALTHY=1
      break
    fi
  fi
  i=$((i + 1))
  sleep 2
done
if [ "$HEALTHY" -ne 1 ]; then
  echo "Fresh restore-db did not become healthy. Inspect project $PROJECT; no cleanup performed." >&2
  exit 1
fi

echo "STEP 2/3: decrypt, verify HMAC/checksums, restore and compare every table"
set +e
docker compose --project-name "$PROJECT" --file "$COMPOSE_FILE" run --rm --no-deps restore \
  >"$OUTPUT_FILE" 2>"$STDERR_FILE"
RESTORE_RC=$?
set -e
if [ "$RESTORE_RC" -ne 0 ]; then
  echo "Restore failed with exit code $RESTORE_RC. Inspect project $PROJECT and runtime logs; no cleanup performed." >&2
  exit 1
fi

END_EPOCH="$(python3 -c 'import time; print(time.time())')"

echo "STEP 3/3: validate restore report and remove the disposable restore environment"
python3 - "$PROJECT" "$BACKUP_ID" "$START_EPOCH" "$END_EPOCH" \
  "$BACKUP_DIR" "$OUTPUT_FILE" "$REPORT_FILE" <<'PY'
from __future__ import annotations

import json
import sys
from pathlib import Path

project, backup_id, start_s, end_s, backup_dir_s, output_s, report_s = sys.argv[1:]
backup_dir = Path(backup_dir_s)
output_path = Path(output_s)
report_path = Path(report_s)

manifest = json.loads(
    (backup_dir / f"t3a_backup_{backup_id}.manifest.json").read_text(encoding="utf-8")
)
report = None
for line in output_path.read_text(encoding="utf-8", errors="replace").splitlines():
    line = line.strip()
    if not line.startswith("{"):
        continue
    try:
        candidate = json.loads(line)
    except json.JSONDecodeError:
        continue
    if isinstance(candidate, dict) and candidate.get("event") == "t3a_restore_completed":
        report = candidate
        break
if report is None:
    raise SystemExit("restore report JSON not found")
required_true = (
    "fingerprint_match",
    "hmac_verified",
    "ciphertext_sha256_match",
    "plaintext_sha256_match",
)
if any(report.get(field) is not True for field in required_true):
    raise SystemExit("restore report has failed verification fields")
if report.get("backup_id") != backup_id:
    raise SystemExit("restore report backup id mismatch")
if manifest.get("backup_id") != backup_id:
    raise SystemExit("manifest backup id mismatch")

start = float(start_s)
end = float(end_s)
backup_epoch = manifest.get("created_epoch")
age_before_restore = end - float(backup_epoch) if isinstance(backup_epoch, (int, float)) else None
summary = {
    "event": "t3a_restore_drill_completed",
    "project": project,
    "backup_id": backup_id,
    "source_backup_created_at": manifest.get("created_at"),
    "source_backup_age_seconds_at_completion": (
        round(age_before_restore, 3) if age_before_restore is not None else None
    ),
    "rto_seconds_from_clean_project_to_verified_restore": round(end - start, 3),
    "restore_report": report,
    "cleanup": "pending",
}
report_path.write_text(
    json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
PY

docker compose --project-name "$PROJECT" --file "$COMPOSE_FILE" down -v --remove-orphans >/dev/null

if docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --quiet | grep -q .; then
  echo "Restore environment cleanup left containers behind." >&2
  exit 1
fi

python3 - "$REPORT_FILE" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
summary = json.loads(path.read_text(encoding="utf-8"))
summary["cleanup"] = "completed"
path.write_text(
    json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print("RESTORE_DRILL_COMPLETED")
print(f"restore_report={path}")
print(f"rto_seconds={summary['rto_seconds_from_clean_project_to_verified_restore']}")
PY
