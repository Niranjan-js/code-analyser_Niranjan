#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="${REPO_DIR:-/repo}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PATCH="${PATCH:-$SCRIPT_DIR/reference.patch}"

echo "[solve] Applying reference patch for JSONCPP-003..."
cd "$REPO_DIR"
git apply --whitespace=fix "$PATCH"
echo "[solve] Patch applied cleanly."
