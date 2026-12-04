#!/usr/bin/env bash
set -u

mkdir -p /logs/verifier
REPO_DIR="${REPO_DIR:-/repo}"
TESTS_DIR="${TESTS_DIR:-$(cd "$(dirname "$0")" && pwd)}"

cd "$REPO_DIR"

FEAT_OK=0
REG_OK=0

TMP_FEAT="$REPO_DIR/src/__tests__/__tf_feature_test_zod_005_feature.test.ts"
cleanup() { rm -f "$TMP_FEAT"; }
trap cleanup EXIT
cp "$TESTS_DIR/feature_tests/test_zod_005_feature.test.ts" "$TMP_FEAT"

echo "[test] Running fail_to_pass Vitest feature tests (test_zod_005_feature.test.ts)..."
if npx --no-install vitest run --config configs/vitest.config.ts "src/__tests__/__tf_feature_test_zod_005_feature.test.ts"; then
  FEAT_OK=1
fi

echo "[test] Running pass_to_pass Vitest regression tests..."
if TESTS_DIR="$TESTS_DIR" node -e "const fs=require('fs'), cp=require('child_process'), path=require('path'); const args=JSON.parse(fs.readFileSync(path.join(process.env.TESTS_DIR,'pass_to_pass.json'),'utf8')); const r=cp.spawnSync('npx',['--no-install','vitest','run','--config','configs/vitest.config.ts',...args],{stdio:'inherit'}); process.exit(r.status===null?1:r.status);"; then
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
