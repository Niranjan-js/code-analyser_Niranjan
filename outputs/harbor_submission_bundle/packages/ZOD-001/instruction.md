# ZOD-001: Deterministic Schema Structural Fingerprinting

- **Repository:** https://github.com/colinhacks/zod.git
- **Base commit:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Difficulty:** medium
- **Feature area:** schema introspection / structural fingerprinting
- **Extension point:** `types.ZodType`

---

## Description

Zod provides runtime parsing (`parse` / `safeParse`) and introspection via `_def.typeName`, but offers no built-in deterministic helper to serialize a schema's structural shape (object keys sorted, element/union/optional wrappers, literal values) into a canonical descriptor or stable hash digest.

Implement `src/fingerprint.ts` (re-exported via `src/external.ts` / `src/index.ts`):
  - `describeSchemaStructure(schema)` produces a deterministic canonical structural string.
  - `fingerprintSchema(schema)` returns an FNV-1a 32-bit hex digest prefixed with `'zf1_'`.
  - `schemasMatchStructurally(a, b)` compares two schemas structurally even when object keys were defined in different property orders.

---

## Acceptance Criteria

- describeSchemaStructure(schema) traverses primitive, optional, nullable, array, union, literal, and object schemas
- fingerprintSchema(schema) returns stable 'zf1_<8hex>' identifiers
- Object schemas with identical properties declared in different order produce identical fingerprints
- Different constraints or optionality change the resulting structural fingerprint

---

## Test Strategy

Use Vitest to verify canonical structural descriptions, key-order invariance, and distinct digests.

---

## Novelty Verification Evidence

- Target modules ['src/fingerprint.ts'] do not exist in baseline
- Symbols ['fingerprintSchema', 'describeSchemaStructure', 'schemasMatchStructurally'] absent from production AST
- Keywords ['fingerprintSchema', 'describeSchemaStructure', 'schemasMatchStructurally'] absent across 13 source files
- Test functions ['fingerprintSchema returns deterministic zf1 digest', 'object schemas ignore key declaration order', 'distinct wrappers produce distinct fingerprints'] absent across 59 test files
- Semantic similarity max=0.125 < 0.78 (nearest baseline concept: src/index.ts)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~95 lines of TypeScript.
