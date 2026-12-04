import { test, expect } from "vitest";
import {
  z,
  getSchemaDepth,
  collectSchemaPaths,
  assertMaxSchemaDepth,
} from "../index";

test("getSchemaDepth and collectSchemaPaths measure nested shapes", () => {
  expect(getSchemaDepth(z.string())).toBe(1);
  const schema = z.object({
    name: z.string(),
    items: z.array(z.number()).optional(),
  });
  expect(getSchemaDepth(schema)).toBe(4);
  const paths = collectSchemaPaths(schema);
  expect(paths).toEqual([
    { path: "items[]", typeName: "ZodNumber", optional: true },
    { path: "name", typeName: "ZodString", optional: false },
  ]);
});

test("assertMaxSchemaDepth handles unions and throws when depth exceeds maxDepth", () => {
  const unionSchema = z.union([z.string(), z.object({ nested: z.number() })]);
  expect(getSchemaDepth(unionSchema)).toBe(3);
  const deep = z.object({ a: z.object({ b: z.string() }) });
  expect(assertMaxSchemaDepth(deep, 3)).toBe(true);
  expect(() => assertMaxSchemaDepth(deep, 2)).toThrow(/exceeds maximum/);
});
