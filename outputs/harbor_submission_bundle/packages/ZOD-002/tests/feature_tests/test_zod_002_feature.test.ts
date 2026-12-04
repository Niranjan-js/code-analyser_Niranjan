import { test, expect } from "vitest";
import {
  z,
  ZodError,
  groupIssuesByPath,
  formatErrorSummary,
  countIssuesByCode,
} from "../index";

test("groupIssuesByPath maps root and nested dot paths", () => {
  const schema = z.object({ user: z.object({ age: z.number(), tags: z.array(z.string()) }) });
  const parsed = schema.safeParse({ user: { age: "bad", tags: [123] } });
  expect(parsed.success).toBe(false);
  if (!parsed.success) {
    const grouped = groupIssuesByPath(parsed.error);
    expect(grouped["user.age"]).toHaveLength(1);
    expect(grouped["user.tags.0"]).toHaveLength(1);
    const summary = formatErrorSummary(parsed.error);
    expect(summary).toContain("user.age:");
    expect(summary).toContain("user.tags.0:");
    const counts = countIssuesByCode(parsed.error);
    expect(counts.invalid_type).toBe(2);
  }
});

test("formatErrorSummary returns empty string for empty ZodError", () => {
  expect(formatErrorSummary(new ZodError([]))).toBe("");
});
