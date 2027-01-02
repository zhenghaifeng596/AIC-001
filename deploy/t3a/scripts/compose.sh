#!/bin/sh
# Stable entry point for the T3-A Compose project.
#
# Usage: deploy/t3a/scripts/compose.sh <docker compose arguments>
set -eu

T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
export T3A_RUNTIME_DIR

if [ ! -f "$T3A_RUNTIME_DIR/.provisioned" ]; then
  echo "T3A runtime is not provisioned; run provision-runtime.sh first." >&2
  exit 1
fi

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
COMPOSE_DIR="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"

exec docker compose \
  --project-name aic001-t3a \
  --file "$COMPOSE_DIR/compose.yaml" \
  "$@"
