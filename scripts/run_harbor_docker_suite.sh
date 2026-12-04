#!/usr/bin/env bash
# Mission 2: Execute Harbor lint + live Docker NOP (reward=0) and ORACLE (reward=1)
# across all generated task packages on a Linux/macOS/WSL host with Docker running.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PACKAGES_DIR="${1:-$ROOT_DIR/outputs/packages}"
OUT_DIR="${2:-$ROOT_DIR/outputs/validation_reports/harbor_runs_docker}"

if ! command -v harbor >/dev/null 2>&1; then
  echo "[ERROR] harbor CLI not found on PATH." >&2
  exit 1
fi
if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "[BLOCKED] Docker daemon is not installed or running on this host." >&2
  exit 2
fi

mkdir -p "$OUT_DIR"
SUMMARY_FILE="$OUT_DIR/docker_execution_summary.tsv"
printf "task_id\tlint\tnop_reward\toracle_reward\tstatus\n" > "$SUMMARY_FILE"

FAILURES=0
for pkg in "$PACKAGES_DIR"/*; do
  [ -d "$pkg" ] || continue
  tid="$(basename "$pkg")"
  echo "============================================================"
  echo "[Harbor Suite] Validating package: $tid"

  harbor lint "$pkg"
  LINT_STATUS="PASS"

  NOP_OUT="$OUT_DIR/$tid/nop"
  ORA_OUT="$OUT_DIR/$tid/oracle"
  mkdir -p "$NOP_OUT" "$ORA_OUT"

  echo "[Harbor Suite] Running NOP container for $tid (expect reward=0)..."
  harbor run -p "$pkg" -a nop -k 1 -o "$NOP_OUT" --no-delete -y || true
  NOP_REWARD="$(find "$NOP_OUT" -name reward.txt -exec cat {} \; 2>/dev/null | head -n 1 | tr -d '[:space:]')"

  echo "[Harbor Suite] Running ORACLE container for $tid (expect reward=1)..."
  harbor run -p "$pkg" -a oracle -k 1 -o "$ORA_OUT" --no-delete -y || true
  ORA_REWARD="$(find "$ORA_OUT" -name reward.txt -exec cat {} \; 2>/dev/null | head -n 1 | tr -d '[:space:]')"

  STATUS="PASS"
  if [ "$NOP_REWARD" != "0" ] && [ "$NOP_REWARD" != "0.0" ]; then
    STATUS="FAIL_NOP($NOP_REWARD)"
    FAILURES=$((FAILURES + 1))
  elif [ "$ORA_REWARD" != "1" ] && [ "$ORA_REWARD" != "1.0" ]; then
    STATUS="FAIL_ORACLE($ORA_REWARD)"
    FAILURES=$((FAILURES + 1))
  fi

  printf "%s\t%s\t%s\t%s\t%s\n" "$tid" "$LINT_STATUS" "${NOP_REWARD:-missing}" "${ORA_REWARD:-missing}" "$STATUS" >> "$SUMMARY_FILE"
  echo "[Harbor Suite] $tid -> lint=$LINT_STATUS nop=$NOP_REWARD oracle=$ORA_REWARD status=$STATUS"
done

cat "$SUMMARY_FILE"
if [ "$FAILURES" -gt 0 ]; then
  echo "[Harbor Suite] Completed with $FAILURES failure(s)." >&2
  exit 1
fi
echo "[Harbor Suite] ALL packages verified in live Docker containers."
