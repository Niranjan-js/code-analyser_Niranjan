# JSONCPP-002: Deterministic Canonical JSON Serializer

- **Repository:** https://github.com/open-source-parsers/jsoncpp.git
- **Base commit:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Difficulty:** medium
- **Feature area:** canonical serialization
- **Extension point:** `include.json.writer.StreamWriterBuilder`

---

## Description

JsonCpp's existing `FastWriter` and `StreamWriterBuilder` serialize objects without configurable normalized compact canonicalization guarantees across nested object/array structures.

Implement `include/json/canonical_writer.h` + `src/lib_json/json_canonical_writer.cpp` (included from `json/json.h`):
  - `Json::CanonicalWriter` with `String write(const Value& root) const` and `bool escapeUnicode() const` produces single-line deterministic output with sorted object keys, minimal JSON string escaping, and no extraneous whitespace.

---

## Acceptance Criteria

- Object keys are emitted deterministically in sorted lexicographic order at every depth
- Strings escape quotes, backslashes, and control characters per RFC 8259
- Booleans, null, integers, reals, and nested arrays serialize compactly without whitespace

---

## Test Strategy

Compile C++ feature tests comparing insertion-order-independent canonical outputs.

---

## Novelty Verification Evidence

- Target modules ['include/json/canonical_writer.h', 'src/lib_json/json_canonical_writer.cpp'] do not exist in baseline
- Symbols ['CanonicalWriter', 'writeCanonical'] absent from production AST
- Keywords ['CanonicalWriter', 'writeCanonical'] absent across 14 source files
- Test functions ['jsoncpp_002_cpp_contract'] absent across 6 test files
- Semantic similarity max=0.160 < 0.78 (nearest baseline concept: include/json/writer.h)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~120 lines of C++11.
