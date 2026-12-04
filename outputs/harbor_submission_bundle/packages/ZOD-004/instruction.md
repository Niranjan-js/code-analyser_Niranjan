# ZOD-004: Recursive Schema Nesting Depth and Leaf Path Inspector

- **Repository:** https://github.com/colinhacks/zod.git
- **Base commit:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Difficulty:** medium
- **Feature area:** schema traversal / depth guard
- **Extension point:** `types.ZodArray`

---

## Description

Large runtime schemas composed of deeply nested `ZodObject`, `ZodArray`, `ZodOptional`, and wrapper types have no built-in static traversal utility for measuring nesting depth or enumerating leaf validation paths.

Implement `src/helpers/schemaInspector.ts` (re-exported via `src/external.ts`):
  - `getSchemaDepth(schema)` returns the maximum structural nesting depth (minimum 1 for primitives).
  - `collectSchemaPaths(schema)` enumerates `{ path, typeName, optional }` descriptors in sorted path order.
  - `assertMaxSchemaDepth(schema, maxDepth)` returns `true` within budget or throws an explicit Error.

---

## Acceptance Criteria

- getSchemaDepth returns 1 for primitives and increments across nested objects and arrays
- collectSchemaPaths tracks optional wrappers and array item paths ('items[]')
- assertMaxSchemaDepth throws descriptive Error when depth exceeds maxDepth

---

## Test Strategy

Inspect flat, deeply nested object/array/optional schemas with Vitest.

---

## Novelty Verification Evidence

- Target modules ['src/helpers/schemaInspector.ts'] do not exist in baseline
- Symbols ['getSchemaDepth', 'collectSchemaPaths', 'assertMaxSchemaDepth'] absent from production AST
- Keywords ['getSchemaDepth', 'collectSchemaPaths', 'assertMaxSchemaDepth'] absent across 13 source files
- Test functions ['getSchemaDepth and collectSchemaPaths measure nested shapes', 'assertMaxSchemaDepth handles unions and throws when depth exceeds maxDepth'] absent across 59 test files
- Semantic similarity max=0.123 < 0.78 (nearest baseline concept: src/standard-schema.ts)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~95 lines of TypeScript.
