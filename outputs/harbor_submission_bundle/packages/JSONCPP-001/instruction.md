# JSONCPP-001: RFC 6901 JSON Pointer Lookup and Mutation

- **Repository:** https://github.com/open-source-parsers/jsoncpp.git
- **Base commit:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Difficulty:** medium
- **Feature area:** rfc6901 json pointer navigation
- **Extension point:** `include.json.value.Exception`

---

## Description

JsonCpp currently supports `Json::Path` dot-notation queries (`%.key`), but lacks standard RFC 6901 slash-delimited JSON Pointer resolution with `~1` (`/`) and `~0` (`~`) unescaping.

Implement `include/json/pointer.h` + `src/lib_json/json_pointer.cpp` (included from `json/json.h`):
  - `Json::resolvePointer(const Value& root, const String& pointer, Value const*& out)` resolves empty `""` to root and `/segment/0` tokens with RFC 6901 `~1`/`~0` unescaping.
  - `Json::setPointer(Value& root, const String& pointer, const Value& value)` sets object members or existing/appendable array indices cleanly, returning `false` on malformed pointers.

---

## Acceptance Criteria

- Empty pointer '' resolves to root and rejects non-slash non-empty pointers cleanly
- Escaped segments '~1' and '~0' unescape to '/' and '~' without ordering bugs
- Array index segments index bounds safely and support setPointer writes

---

## Test Strategy

Compile standalone C++ test linked to JsonCpp exercising RFC 6901 vectors, escapes, and mutation.

---

## Novelty Verification Evidence

- Target modules ['include/json/pointer.h', 'src/lib_json/json_pointer.cpp'] do not exist in baseline
- Symbols ['resolvePointer', 'setPointer'] absent from production AST
- Keywords ['resolvePointer', 'setPointer'] absent across 14 source files
- Test functions ['jsoncpp_001_cpp_contract'] absent across 6 test files
- Semantic similarity max=0.098 < 0.78 (nearest baseline concept: include/json/allocator.h)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~130 lines of C++11.
