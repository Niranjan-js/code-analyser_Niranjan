import { test, expect } from "vitest";
import { z, parseWithFallback, pickValidFields } from "../index";

test("parseWithFallback returns data on success and fallback on failure", () => {
  const schema = z.number().min(10);
  const ok = parseWithFallback(schema, 20, 0);
  expect(ok).toEqual({ ok: true, data: 20 });

  const fail = parseWithFallback(schema, 2, -1);
  expect(fail.ok).toBe(false);
  expect(fail.data).toBe(-1);
  if (!fail.ok) expect(fail.error.issues.length).toBeGreaterThan(0);
});

test("pickValidFields retains valid keys and tracks rejected paths", () => {
  const userSchema = z.object({ name: z.string().trim(), age: z.number().int(), role: z.string() });
  const res = pickValidFields(userSchema, { name: "  Alice  ", age: "not-num", role: "admin" });
  expect(res.valid).toEqual({ name: "Alice", role: "admin" });
  expect(res.rejectedPaths).toEqual(["age"]);
  expect(pickValidFields(userSchema, null)).toEqual({ valid: {}, rejectedPaths: ["<root>"] });
});
