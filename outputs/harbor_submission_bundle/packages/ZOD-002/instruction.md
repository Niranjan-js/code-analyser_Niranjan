# ZOD-002: Structured ZodError Path Summary Formatter

- **Repository:** https://github.com/colinhacks/zod.git
- **Base commit:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Difficulty:** easy
- **Feature area:** error diagnostics / path formatting
- **Extension point:** `types.ZodObject`

---

## Description

Zod's `ZodError` exposes `flatten()` and `format()`, which either collapse deep paths to top-level field names or nest objects recursively, lacking a flat dot-path reporter and issue-code histogram for API error logging.

Implement `src/helpers/errorFormatter.ts` (re-exported via `src/external.ts`):
  - `groupIssuesByPath(error)` groups issue messages keyed by dot-joined path (`'<root>'` when empty).
  - `formatErrorSummary(error, separator='; ')` produces single-line `'path: message'` diagnostic summaries.
  - `countIssuesByCode(error)` computes a frequency map keyed by `ZodIssueCode`.

---

## Acceptance Criteria

- groupIssuesByPath maps empty paths to '<root>' and nested paths like ['user', 'tags', 0] to 'user.tags.0'
- formatErrorSummary joins formatted entries reliably and handles empty ZodError instances
- countIssuesByCode accurately aggregates multi-issue ZodError code counts

---

## Test Strategy

Parse invalid nested objects with safeParse and inspect formatted summaries and issue counts in Vitest.

---

## Novelty Verification Evidence

- Target modules ['src/helpers/errorFormatter.ts'] do not exist in baseline
- Symbols ['formatErrorSummary', 'groupIssuesByPath', 'countIssuesByCode'] absent from production AST
- Keywords ['formatErrorSummary', 'groupIssuesByPath', 'countIssuesByCode'] absent across 13 source files
- Test functions ['groupIssuesByPath maps root and nested dot paths', 'formatErrorSummary returns empty string for empty ZodError'] absent across 59 test files
- Semantic similarity max=0.176 < 0.78 (nearest baseline concept: src/ZodError.ts)

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve existing public API exports, strict types, and passing upstream test suites.
- Estimated implementation size: ~65 lines of TypeScript.
