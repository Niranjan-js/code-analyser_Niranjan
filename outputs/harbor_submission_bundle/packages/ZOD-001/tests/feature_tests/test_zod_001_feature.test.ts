import { test, expect } from "vitest";
import {
  z,
  fingerprintSchema,
  describeSchemaStructure,
  schemasMatchStructurally,
} from "../index";

test("fingerprintSchema returns deterministic zf1 digest", () => {
  const fp = fingerprintSchema(z.string());
  expect(fp).toMatch(/^zf1_[0-9a-f]{8}$/);
  expect(describeSchemaStructure(z.string())).toBe("ZodString");
});

test("object schemas ignore key declaration order", () => {
  const a = z.object({ id: z.number(), name: z.string() });
  const b = z.object({ name: z.string(), id: z.number() });
  expect(schemasMatchStructurally(a, b)).toBe(true);
  expect(fingerprintSchema(a)).toBe(fingerprintSchema(b));
});

test("distinct wrappers produce distinct fingerprints", () => {
  const req = z.object({ a: z.string(), items: z.array(z.literal("ok")) });
  const opt = z.object({ a: z.string().optional(), items: z.array(z.literal("ok")) });
  expect(schemasMatchStructurally(req, opt)).toBe(false);
});
