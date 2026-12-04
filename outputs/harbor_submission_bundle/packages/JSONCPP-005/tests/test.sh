#!/usr/bin/env bash
set -u

mkdir -p /logs/verifier
REPO_DIR="${REPO_DIR:-/repo}"
TESTS_DIR="${TESTS_DIR:-$(cd "$(dirname "$0")" && pwd)}"

cd "$REPO_DIR"

FEAT_OK=0
REG_OK=0

BUILD_DIR="/tmp/jcpp_verify_build"
cmake -S "$REPO_DIR" -B "$BUILD_DIR" -G Ninja -DBUILD_OBJECT_LIBS=OFF -DJSONCPP_WITH_TESTS=ON -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DJSONCPP_WITH_WARNING_AS_ERROR=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD_DIR" --parallel

echo "[test] Building & running fail_to_pass C++ feature tests (test_jsoncpp_005_feature.cpp)..."
if g++ -std=c++11 -Wall -Wextra -I"$REPO_DIR/include" "$TESTS_DIR/feature_tests/test_jsoncpp_005_feature.cpp" "$BUILD_DIR"/lib/libjsoncpp.a -o /tmp/tf_feat_test && /tmp/tf_feat_test; then
  FEAT_OK=1
elif g++ -std=c++11 -Wall -Wextra -I"$REPO_DIR/include" "$TESTS_DIR/feature_tests/test_jsoncpp_005_feature.cpp" -L"$BUILD_DIR/lib" -Wl,-rpath,"$BUILD_DIR/lib" -ljsoncpp -o /tmp/tf_feat_test && /tmp/tf_feat_test; then
  FEAT_OK=1
fi

echo "[test] Running pass_to_pass CTest regression tests..."
if ctest --test-dir "$BUILD_DIR" -R "jsoncpp_test" --output-on-failure; then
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
