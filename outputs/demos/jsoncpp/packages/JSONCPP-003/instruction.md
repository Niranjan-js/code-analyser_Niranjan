# JSONCPP-003: RFC 7396 JSON Merge Patch Diff and Apply

- **Repository:** https://github.com/open-source-parsers/jsoncpp.git
- **Base commit:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Difficulty:** medium
- **Feature area:** rfc7396 merge patch & diff
- **Extension point:** `include.json.reader.CharReaderBuilder`

---

## Description

JsonCpp builds and parses JSON values independently, with no built-in RFC 7396 merge patch applicator or generator for updating configuration trees.

Implement `include/json/diff_merge.h` + `src/lib_json/json_diff_merge.cpp` (included from `json/json.h`):
  - `Json::applyMergePatch(Value& target, const Value& patch)` applies RFC 7396 semantics (null removes object keys, nested objects merge recursively, arrays/scalars replace cleanly).
  - `Json::computeMergePatch(const Value& source, const Value& target)` derives the minimal merge patch.

---

## Acceptance Criteria

- applyMergePatch merges nested object keys recursively and deletes keys mapped to Json::nullValue
- Non-object patch replaces target value completely
- computeMergePatch emits null removals for deleted keys and round-trips via applyMergePatch

---

## Test Strategy

Compile C++ feature test verifying RFC 7396 test vectors and round-trip compute+apply equivalence.

---

## Novelty Verification Evidence

- Target modules ['include/json/diff_merge.h', 'src/lib_json/json_diff_merge.cpp'] do not exist in baseline
- Symbols ['applyMergePatch', 'computeMergePatch'] absent from production AST
- Keywords ['applyMergePatch', 'computeMergePatch'] absent across 14 source files
- Test functions ['jsoncpp_003_cpp_contract'] absent across 6 test files
- Semantic similarity max=0.083 < 0.78 (nearest baseline concept: include/json/version.h)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~110 lines of C++11.
