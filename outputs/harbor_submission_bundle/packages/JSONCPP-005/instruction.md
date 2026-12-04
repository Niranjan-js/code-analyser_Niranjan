# JSONCPP-005: Declarative Object Shape Validation

- **Repository:** https://github.com/open-source-parsers/jsoncpp.git
- **Base commit:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Difficulty:** medium
- **Feature area:** declarative object schema validation
- **Extension point:** `include.json.writer.StreamWriter`

---

## Description

JsonCpp provides `Value::isMember` and typed predicates (`isInt`, `isString`), but no declarative validator for verifying required fields, field `ValueType`, and unexpected-key policies in one pass.

Implement `include/json/validator.h` + `src/lib_json/json_validator.cpp` (included from `json/json.h`):
  - `Json::SchemaFieldRule` describes `{ name, expectedType, required }`.
  - `Json::JsonShapeValidator::validate(const Value& doc, const std::vector<SchemaFieldRule>& rules, bool strictUnknownKeys = false)` checks root objecthood, missing required keys, type compatibility, and returns a structured vector of human-readable error strings.

---

## Acceptance Criteria

- Non-object inputs report an explicit error when rules are provided
- Missing required keys and mismatched ValueTypes (allowing int->real widening optionally) report exact field names
- strictUnknownKeys=true flags keys absent from the declared SchemaFieldRule list

---

## Test Strategy

Compile C++ feature test covering valid payloads, missing required keys, wrong types, and strict mode.

---

## Novelty Verification Evidence

- Target modules ['include/json/validator.h', 'src/lib_json/json_validator.cpp'] do not exist in baseline
- Symbols ['SchemaFieldRule', 'JsonShapeValidator'] absent from production AST
- Keywords ['SchemaFieldRule', 'JsonShapeValidator'] absent across 14 source files
- Test functions ['jsoncpp_005_cpp_contract'] absent across 6 test files
- Semantic similarity max=0.116 < 0.78 (nearest baseline concept: include/json/reader.h)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~105 lines of C++11.
