# ZOD-005: Schema-Guided Sensitive Field Redaction

- **Repository:** https://github.com/colinhacks/zod.git
- **Base commit:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Difficulty:** easy
- **Feature area:** data privacy / schema-guided redaction
- **Extension point:** `types.ZodUnion`

---

## Description

Zod allows annotating schemas with `.describe(...)` metadata, but offers no built-in redactor to clone and mask sensitive fields prior to logging validated payloads.

Implement `src/helpers/redactSensitive.ts` (re-exported via `src/external.ts`):
  - `redactSensitiveFields(schema, data, mask='[REDACTED]')` recursively walks `data` alongside `schema`, redacting string/primitive leaf values when either the schema description contains sensitive markers (`secret`, `password`, `token`, `apiKey`) or the key name matches sensitive conventions.
  - Preserves immutability (never mutates original `data`) and traverses nested objects and arrays.

---

## Acceptance Criteria

- Fields annotated with sensitive .describe() labels or sensitive key names are replaced with mask
- Nested objects and arrays of objects are redacted recursively
- Original input object reference remains completely unmutated

---

## Test Strategy

Verify recursive redaction, immutability, and custom mask tokens using Vitest.

---

## Novelty Verification Evidence

- Target modules ['src/helpers/redactSensitive.ts'] do not exist in baseline
- Symbols ['redactSensitiveFields'] absent from production AST
- Keywords ['redactSensitiveFields'] absent across 13 source files
- Test functions ['redactSensitiveFields masks sensitive descriptions, arrays, and key names without mutating input'] absent across 59 test files
- Semantic similarity max=0.082 < 0.78 (nearest baseline concept: src/index.ts)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~80 lines of TypeScript.
