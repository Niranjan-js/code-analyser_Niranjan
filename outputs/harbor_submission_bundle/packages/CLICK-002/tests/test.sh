#!/usr/bin/env bash
set -u

mkdir -p /logs/verifier
REPO_DIR="${REPO_DIR:-/repo}"
TESTS_DIR="${TESTS_DIR:-$(cd "$(dirname "$0")" && pwd)}"

cd "$REPO_DIR"

FEAT_OK=0
REG_OK=0

echo "[test] Running fail_to_pass feature tests (test_click_002_feature.py)..."
if python -m pytest "$TESTS_DIR/feature_tests/test_click_002_feature.py" -v --tb=short; then
  FEAT_OK=1
fi

echo "[test] Running pass_to_pass regression tests..."
if TESTS_DIR="$TESTS_DIR" python -c "import json, os, subprocess, sys; p = os.path.join(os.environ['TESTS_DIR'], 'pass_to_pass.json'); f = open(p, encoding='utf-8'); args = json.load(f); f.close(); sys.exit(subprocess.call([sys.executable, '-m', 'pytest', '-q', '--tb=short', '--no-header'] + args))"; then
  REG_OK=1
fi

if [ "$FEAT_OK" -eq 1 ] && [ "$REG_OK" -eq 1 ]; then
  echo "1" > /logs/verifier/reward.txt
  echo "[test] VERDICT: PASS (reward=1)"
  exit 0
else
  echo "0" > /logs/verifier/reward.txt
  echo "[test] VERDICT: FAIL (reward=0, feat_ok=$FEAT_OK, reg_ok=$REG_OK)"
  exit 0
fi
