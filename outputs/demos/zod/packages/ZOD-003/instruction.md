# ZOD-003: Resilient Partial Object Extraction and Fallback Parsing

- **Repository:** https://github.com/colinhacks/zod.git
- **Base commit:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Difficulty:** medium
- **Feature area:** resilient parsing / fallback extraction
- **Extension point:** `types.ZodString`

---

## Description

Standard `ZodObject.safeParse` fails the entire object when a single property fails validation, leaving callers without a built-in helper to salvage valid fields or fall back on invalid input.

Implement `src/helpers/safeExtract.ts` (re-exported via `src/external.ts`):
  - `parseWithFallback(schema, data, fallback)` parses `data` with `schema` and returns `fallback` with `{ ok: false, data: fallback, error }` cleanly on failure.
  - `pickValidFields(objectSchema, input)` independently validates every key in `objectSchema.shape` and returns `{ valid, rejectedPaths }`.

---

## Acceptance Criteria

- parseWithFallback returns parsed data with ok=true when valid and typed fallback with ok=false when invalid
- pickValidFields retains transformed valid properties while listing rejected property names in rejectedPaths
- Non-object inputs return empty valid object and report '<root>' in rejectedPaths

---

## Test Strategy

Exercise parseWithFallback and pickValidFields across valid, partially invalid, and non-object inputs.

---

## Novelty Verification Evidence

- Target modules ['src/helpers/safeExtract.ts'] do not exist in baseline
- Symbols ['parseWithFallback', 'pickValidFields'] absent from production AST
- Keywords ['parseWithFallback', 'pickValidFields'] absent across 13 source files
- Test functions ['parseWithFallback returns data on success and fallback on failure', 'pickValidFields retains valid keys and tracks rejected paths'] absent across 59 test files
- Semantic similarity max=0.173 < 0.78 (nearest baseline concept: src/standard-schema.ts)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~75 lines of TypeScript.
