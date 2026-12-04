# JSONCPP-004: Hierarchical Json::Value Key Flattening

- **Repository:** https://github.com/open-source-parsers/jsoncpp.git
- **Base commit:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Difficulty:** easy
- **Feature area:** tree flattening & leaf metrics
- **Extension point:** `include.json.value.ValueIteratorBase`

---

## Description

Deeply nested `Json::Value` configurations often need flat key-value maps for environment overrides or diagnostics without writing ad-hoc recursive visitors.

Implement `include/json/flatten.h` + `src/lib_json/json_flatten.cpp` (included from `json/json.h`):
  - `Json::flattenJson(const Value& root, const String& separator = ".")` returns `std::map<String, Value>` mapping scalar leaf nodes cleanly (`a.b`, `arr[0].id`).
  - `Json::countJsonLeaves(const Value& root)` counts primitive/empty container leaves cleanly.

---

## Acceptance Criteria

- Nested objects flatten into separator-delimited keys preserving scalar Value types
- Arrays flatten with bracketed integer indices ('items[0].name')
- Empty objects/arrays are handled safely without dropping entries or infinite recursion

---

## Test Strategy

Compile C++ feature test flattening nested objects, arrays, and empty containers.

---

## Novelty Verification Evidence

- Target modules ['include/json/flatten.h', 'src/lib_json/json_flatten.cpp'] do not exist in baseline
- Symbols ['flattenJson', 'countJsonLeaves'] absent from production AST
- Keywords ['flattenJson', 'countJsonLeaves'] absent across 14 source files
- Test functions ['jsoncpp_004_cpp_contract'] absent across 6 test files
- Semantic similarity max=0.094 < 0.78 (nearest baseline concept: include/json/reader.h)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~95 lines of C++11.
