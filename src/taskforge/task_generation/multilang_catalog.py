"""
multilang_catalog.py
====================
Real multi-language feature tasks, source implementations, patch specs, and
feature tests for:
  - colinhacks/zod (TypeScript / Vitest, tag v3.24.2) -> ZOD-001 .. ZOD-005
  - open-source-parsers/jsoncpp (C++11 / CMake+CTest, tag 1.9.6) -> JSONCPP-001 .. JSONCPP-005
"""

from __future__ import annotations

import textwrap

# ===========================================================================
# ZOD (TypeScript / Vitest) — 5 Distinct Tasks, Modules, & Feature Tests
# ===========================================================================

ZOD_TASK_TEMPLATES: list[dict] = [
    {
        "task_id": "ZOD-001",
        "title": "Deterministic Schema Structural Fingerprinting",
        "description": (
            "Zod provides runtime parsing (`parse` / `safeParse`) and introspection via `_def.typeName`, "
            "but offers no built-in deterministic helper to serialize a schema's structural shape "
            "(object keys sorted, element/union/optional wrappers, literal values) into a canonical "
            "descriptor or stable hash digest.\n\n"
            "Implement `src/fingerprint.ts` (re-exported via `src/external.ts` / `src/index.ts`):\n"
            "  - `describeSchemaStructure(schema)` produces a deterministic canonical structural string.\n"
            "  - `fingerprintSchema(schema)` returns an FNV-1a 32-bit hex digest prefixed with `'zf1_'`.\n"
            "  - `schemasMatchStructurally(a, b)` compares two schemas structurally even when object keys "
            "were defined in different property orders."
        ),
        "feature_area": "schema introspection / structural fingerprinting",
        "extension_point": "types.ZodType",
        "acceptance_criteria": [
            "describeSchemaStructure(schema) traverses primitive, optional, nullable, array, union, literal, and object schemas",
            "fingerprintSchema(schema) returns stable 'zf1_<8hex>' identifiers",
            "Object schemas with identical properties declared in different order produce identical fingerprints",
            "Different constraints or optionality change the resulting structural fingerprint",
        ],
        "test_strategy": "Use Vitest to verify canonical structural descriptions, key-order invariance, and distinct digests.",
        "target_modules": ["src/fingerprint.ts"],
        "target_signatures": [],
        "feature_keywords": ["fingerprintSchema", "describeSchemaStructure", "schemasMatchStructurally"],
        "feature_symbols": ["fingerprintSchema", "describeSchemaStructure", "schemasMatchStructurally"],
        "difficulty": "medium",
        "estimated_loc": 95,
    },
    {
        "task_id": "ZOD-002",
        "title": "Structured ZodError Path Summary Formatter",
        "description": (
            "Zod's `ZodError` exposes `flatten()` and `format()`, which either collapse deep paths to "
            "top-level field names or nest objects recursively, lacking a flat dot-path reporter and "
            "issue-code histogram for API error logging.\n\n"
            "Implement `src/helpers/errorFormatter.ts` (re-exported via `src/external.ts`):\n"
            "  - `groupIssuesByPath(error)` groups issue messages keyed by dot-joined path (`'<root>'` when empty).\n"
            "  - `formatErrorSummary(error, separator='; ')` produces single-line `'path: message'` diagnostic summaries.\n"
            "  - `countIssuesByCode(error)` computes a frequency map keyed by `ZodIssueCode`."
        ),
        "feature_area": "error diagnostics / path formatting",
        "extension_point": "types.ZodObject",
        "acceptance_criteria": [
            "groupIssuesByPath maps empty paths to '<root>' and nested paths like ['user', 'tags', 0] to 'user.tags.0'",
            "formatErrorSummary joins formatted entries reliably and handles empty ZodError instances",
            "countIssuesByCode accurately aggregates multi-issue ZodError code counts",
        ],
        "test_strategy": "Parse invalid nested objects with safeParse and inspect formatted summaries and issue counts in Vitest.",
        "target_modules": ["src/helpers/errorFormatter.ts"],
        "target_signatures": [],
        "feature_keywords": ["formatErrorSummary", "groupIssuesByPath", "countIssuesByCode"],
        "feature_symbols": ["formatErrorSummary", "groupIssuesByPath", "countIssuesByCode"],
        "difficulty": "easy",
        "estimated_loc": 65,
    },
    {
        "task_id": "ZOD-003",
        "title": "Resilient Partial Object Extraction and Fallback Parsing",
        "description": (
            "Standard `ZodObject.safeParse` fails the entire object when a single property fails validation, "
            "leaving callers without a built-in helper to salvage valid fields or fall back on invalid input.\n\n"
            "Implement `src/helpers/safeExtract.ts` (re-exported via `src/external.ts`):\n"
            "  - `parseWithFallback(schema, data, fallback)` parses `data` with `schema` and returns `fallback` "
            "with `{ ok: false, data: fallback, error }` cleanly on failure.\n"
            "  - `pickValidFields(objectSchema, input)` independently validates every key in `objectSchema.shape` "
            "and returns `{ valid, rejectedPaths }`."
        ),
        "feature_area": "resilient parsing / fallback extraction",
        "extension_point": "types.ZodString",
        "acceptance_criteria": [
            "parseWithFallback returns parsed data with ok=true when valid and typed fallback with ok=false when invalid",
            "pickValidFields retains transformed valid properties while listing rejected property names in rejectedPaths",
            "Non-object inputs return empty valid object and report '<root>' in rejectedPaths",
        ],
        "test_strategy": "Exercise parseWithFallback and pickValidFields across valid, partially invalid, and non-object inputs.",
        "target_modules": ["src/helpers/safeExtract.ts"],
        "target_signatures": [],
        "feature_keywords": ["parseWithFallback", "pickValidFields"],
        "feature_symbols": ["parseWithFallback", "pickValidFields"],
        "difficulty": "medium",
        "estimated_loc": 75,
    },
    {
        "task_id": "ZOD-004",
        "title": "Recursive Schema Nesting Depth and Leaf Path Inspector",
        "description": (
            "Large runtime schemas composed of deeply nested `ZodObject`, `ZodArray`, `ZodOptional`, "
            "and wrapper types have no built-in static traversal utility for measuring nesting depth "
            "or enumerating leaf validation paths.\n\n"
            "Implement `src/helpers/schemaInspector.ts` (re-exported via `src/external.ts`):\n"
            "  - `getSchemaDepth(schema)` returns the maximum structural nesting depth (minimum 1 for primitives).\n"
            "  - `collectSchemaPaths(schema)` enumerates `{ path, typeName, optional }` descriptors in sorted path order.\n"
            "  - `assertMaxSchemaDepth(schema, maxDepth)` returns `true` within budget or throws an explicit Error."
        ),
        "feature_area": "schema traversal / depth guard",
        "extension_point": "types.ZodArray",
        "acceptance_criteria": [
            "getSchemaDepth returns 1 for primitives and increments across nested objects and arrays",
            "collectSchemaPaths tracks optional wrappers and array item paths ('items[]')",
            "assertMaxSchemaDepth throws descriptive Error when depth exceeds maxDepth",
        ],
        "test_strategy": "Inspect flat, deeply nested object/array/optional schemas with Vitest.",
        "target_modules": ["src/helpers/schemaInspector.ts"],
        "target_signatures": [],
        "feature_keywords": ["getSchemaDepth", "collectSchemaPaths", "assertMaxSchemaDepth"],
        "feature_symbols": ["getSchemaDepth", "collectSchemaPaths", "assertMaxSchemaDepth"],
        "difficulty": "medium",
        "estimated_loc": 95,
    },
    {
        "task_id": "ZOD-005",
        "title": "Schema-Guided Sensitive Field Redaction",
        "description": (
            "Zod allows annotating schemas with `.describe(...)` metadata, but offers no built-in redactor "
            "to clone and mask sensitive fields prior to logging validated payloads.\n\n"
            "Implement `src/helpers/redactSensitive.ts` (re-exported via `src/external.ts`):\n"
            "  - `redactSensitiveFields(schema, data, mask='[REDACTED]')` recursively walks `data` alongside "
            "`schema`, redacting string/primitive leaf values when either the schema description contains "
            "sensitive markers (`secret`, `password`, `token`, `apiKey`) or the key name matches sensitive conventions.\n"
            "  - Preserves immutability (never mutates original `data`) and traverses nested objects and arrays."
        ),
        "feature_area": "data privacy / schema-guided redaction",
        "extension_point": "types.ZodUnion",
        "acceptance_criteria": [
            "Fields annotated with sensitive .describe() labels or sensitive key names are replaced with mask",
            "Nested objects and arrays of objects are redacted recursively",
            "Original input object reference remains completely unmutated",
        ],
        "test_strategy": "Verify recursive redaction, immutability, and custom mask tokens using Vitest.",
        "target_modules": ["src/helpers/redactSensitive.ts"],
        "target_signatures": [],
        "feature_keywords": ["redactSensitiveFields"],
        "feature_symbols": ["redactSensitiveFields"],
        "difficulty": "easy",
        "estimated_loc": 80,
    },
]

ZOD_NEW_FILES: dict[str, dict[str, str]] = {
    "ZOD-001": {
        "src/fingerprint.ts": textwrap.dedent("""\
            import type { ZodTypeAny } from "./types";

            function fnv1aHex(input: string): string {
              let hash = 0x811c9dc5;
              for (let i = 0; i < input.length; i++) {
                hash ^= input.charCodeAt(i);
                hash = Math.imul(hash, 0x01000193) >>> 0;
              }
              return "zf1_" + hash.toString(16).padStart(8, "0");
            }

            export function describeSchemaStructure(schema: ZodTypeAny): string {
              if (!schema || !schema._def) return "unknown";
              const def: any = schema._def;
              const typeName: string = def.typeName || "unknown";

              if (typeName === "ZodObject") {
                const shape = typeof def.shape === "function" ? def.shape() : def.shape || {};
                const keys = Object.keys(shape).sort();
                const fields = keys.map((k) => `${k}:${describeSchemaStructure(shape[k])}`);
                return `ZodObject(${def.unknownKeys || "strip"}){${fields.join(",")}}`;
              }
              if (typeName === "ZodArray") {
                return `ZodArray<${describeSchemaStructure(def.type)}>`;
              }
              if (typeName === "ZodOptional") {
                return `ZodOptional<${describeSchemaStructure(def.innerType)}>`;
              }
              if (typeName === "ZodNullable") {
                return `ZodNullable<${describeSchemaStructure(def.innerType)}>`;
              }
              if (typeName === "ZodDefault") {
                return `ZodDefault<${describeSchemaStructure(def.innerType)}>`;
              }
              if (typeName === "ZodUnion" && Array.isArray(def.options)) {
                const parts = def.options.map((o: ZodTypeAny) => describeSchemaStructure(o));
                return `ZodUnion<${parts.join("|")}>`;
              }
              if (typeName === "ZodLiteral") {
                return `ZodLiteral(${JSON.stringify(def.value)})`;
              }
              if (typeName === "ZodEffects") {
                return `ZodEffects<${describeSchemaStructure(def.schema)}>`;
              }
              return typeName;
            }

            export function fingerprintSchema(schema: ZodTypeAny): string {
              return fnv1aHex(describeSchemaStructure(schema));
            }

            export function schemasMatchStructurally(a: ZodTypeAny, b: ZodTypeAny): boolean {
              return fingerprintSchema(a) === fingerprintSchema(b);
            }
        """),
    },
    "ZOD-002": {
        "src/helpers/errorFormatter.ts": textwrap.dedent("""\
            import type { ZodError } from "../ZodError";

            export function groupIssuesByPath(error: ZodError<any>): Record<string, string[]> {
              const grouped: Record<string, string[]> = {};
              for (const issue of error.issues) {
                const key = issue.path && issue.path.length > 0 ? issue.path.join(".") : "<root>";
                if (!grouped[key]) grouped[key] = [];
                grouped[key].push(issue.message);
              }
              return grouped;
            }

            export function formatErrorSummary(error: ZodError<any>, separator = "; "): string {
              if (!error.issues || error.issues.length === 0) return "";
              const parts: string[] = [];
              for (const issue of error.issues) {
                const pathLabel = issue.path && issue.path.length > 0 ? issue.path.join(".") : "<root>";
                parts.push(`${pathLabel}: ${issue.message}`);
              }
              return parts.join(separator);
            }

            export function countIssuesByCode(error: ZodError<any>): Record<string, number> {
              const counts: Record<string, number> = {};
              for (const issue of error.issues) {
                const code = String(issue.code);
                counts[code] = (counts[code] || 0) + 1;
              }
              return counts;
            }
        """),
    },
    "ZOD-003": {
        "src/helpers/safeExtract.ts": textwrap.dedent("""\
            import type { ZodError } from "../ZodError";
            import type { ZodObject, ZodRawShape, ZodType } from "../types";

            export type FallbackResult<T> =
              | { ok: true; data: T }
              | { ok: false; data: T; error: ZodError<any> };

            export function parseWithFallback<T>(
              schema: ZodType<T, any, any>,
              data: unknown,
              fallback: T
            ): FallbackResult<T> {
              const res = schema.safeParse(data);
              if (res.success === true) {
                return { ok: true, data: res.data };
              }
              return { ok: false, data: fallback, error: res.error };
            }

            export function pickValidFields<T extends ZodRawShape>(
              objectSchema: ZodObject<T>,
              input: unknown
            ): { valid: Record<string, any>; rejectedPaths: string[] } {
              if (typeof input !== "object" || input === null || Array.isArray(input)) {
                return { valid: {}, rejectedPaths: ["<root>"] };
              }
              const record = input as Record<string, unknown>;
              const shape = objectSchema.shape;
              const valid: Record<string, any> = {};
              const rejectedPaths: string[] = [];

              for (const key of Object.keys(shape)) {
                const fieldSchema = (shape as any)[key];
                const res = fieldSchema.safeParse(record[key]);
                if (res.success === true) {
                  if (typeof res.data !== "undefined") {
                    valid[key] = res.data;
                  }
                } else {
                  rejectedPaths.push(key);
                }
              }
              return { valid, rejectedPaths };
            }
        """),
    },
    "ZOD-004": {
        "src/helpers/schemaInspector.ts": textwrap.dedent("""\
            import type { ZodTypeAny } from "../types";

            export interface SchemaPathEntry {
              path: string;
              typeName: string;
              optional: boolean;
            }

            export function getSchemaDepth(schema: ZodTypeAny): number {
              if (!schema || !schema._def) return 0;
              const def: any = schema._def;
              const typeName: string = def.typeName || "";
              if (typeName === "ZodObject") {
                const shape = typeof def.shape === "function" ? def.shape() : def.shape || {};
                const keys = Object.keys(shape);
                if (keys.length === 0) return 1;
                let maxChild = 0;
                for (const k of keys) {
                  const d = getSchemaDepth(shape[k]);
                  if (d > maxChild) maxChild = d;
                }
                return 1 + maxChild;
              }
              if (typeName === "ZodArray") {
                return 1 + getSchemaDepth(def.type);
              }
              if (typeName === "ZodOptional" || typeName === "ZodNullable" || typeName === "ZodDefault") {
                return 1 + getSchemaDepth(def.innerType);
              }
              if (typeName === "ZodUnion" && Array.isArray(def.options)) {
                let maxChild = 0;
                for (const opt of def.options) {
                  const d = getSchemaDepth(opt);
                  if (d > maxChild) maxChild = d;
                }
                return 1 + maxChild;
              }
              return 1;
            }

            function walkSchemaPaths(
              schema: ZodTypeAny,
              prefix: string,
              optional: boolean,
              out: SchemaPathEntry[]
            ): void {
              const def: any = schema._def || {};
              const typeName: string = def.typeName || "unknown";
              if (typeName === "ZodOptional" || typeName === "ZodDefault") {
                walkSchemaPaths(def.innerType, prefix, true, out);
                return;
              }
              if (typeName === "ZodNullable") {
                walkSchemaPaths(def.innerType, prefix, optional, out);
                return;
              }
              if (typeName === "ZodObject") {
                const shape = typeof def.shape === "function" ? def.shape() : def.shape || {};
                for (const k of Object.keys(shape).sort()) {
                  const nextPath = prefix ? `${prefix}.${k}` : k;
                  walkSchemaPaths(shape[k], nextPath, optional, out);
                }
                return;
              }
              if (typeName === "ZodArray") {
                const arrPath = prefix ? `${prefix}[]` : "[]";
                walkSchemaPaths(def.type, arrPath, optional, out);
                return;
              }
              out.push({ path: prefix || "<root>", typeName, optional });
            }

            export function collectSchemaPaths(schema: ZodTypeAny): SchemaPathEntry[] {
              const out: SchemaPathEntry[] = [];
              walkSchemaPaths(schema, "", false, out);
              return out;
            }

            export function assertMaxSchemaDepth(schema: ZodTypeAny, maxDepth: number): boolean {
              const actual = getSchemaDepth(schema);
              if (actual > maxDepth) {
                throw new Error(`Schema depth ${actual} exceeds maximum allowed depth ${maxDepth}`);
              }
              return true;
            }
        """),
    },
    "ZOD-005": {
        "src/helpers/redactSensitive.ts": textwrap.dedent("""\
            import type { ZodTypeAny } from "../types";

            const SENSITIVE_RE = /(?:secret|password|passwd|token|api[_-]?key|credential)/i;

            function unwrapSchema(schema: ZodTypeAny): { inner: ZodTypeAny; markedSensitive: boolean } {
              let cur: any = schema;
              let markedSensitive = false;
              while (cur && cur._def) {
                const desc: string = cur._def.description || "";
                if (desc && SENSITIVE_RE.test(desc)) {
                  markedSensitive = true;
                }
                if (cur._def.innerType) {
                  cur = cur._def.innerType;
                } else if (cur._def.schema) {
                  cur = cur._def.schema;
                } else {
                  break;
                }
              }
              return { inner: cur, markedSensitive };
            }

            function redactNode(
              schema: ZodTypeAny | undefined,
              val: any,
              keyName: string,
              mask: string
            ): any {
              if (val === null || val === undefined) return val;
              const unwrapped = schema ? unwrapSchema(schema) : { inner: undefined, markedSensitive: false };
              const def: any = unwrapped.inner ? unwrapped.inner._def : {};
              const isSensitiveKey = keyName ? SENSITIVE_RE.test(keyName) : false;

              if (Array.isArray(val)) {
                const elemSchema = def && def.typeName === "ZodArray" ? def.type : undefined;
                return val.map((item) => redactNode(elemSchema, item, "", mask));
              }

              if (typeof val === "object") {
                const shape =
                  def && def.typeName === "ZodObject"
                    ? typeof def.shape === "function"
                      ? def.shape()
                      : def.shape
                    : {};
                const clone: Record<string, any> = {};
                for (const k of Object.keys(val)) {
                  clone[k] = redactNode(shape ? shape[k] : undefined, val[k], k, mask);
                }
                return clone;
              }

              if (unwrapped.markedSensitive || isSensitiveKey) {
                return mask;
              }
              return val;
            }

            export function redactSensitiveFields<T>(
              schema: ZodTypeAny,
              data: T,
              mask = "[REDACTED]"
            ): T {
              return redactNode(schema, data, "", mask) as T;
            }
        """),
    },
}

ZOD_FEATURE_TESTS: dict[str, str] = {
    "ZOD-001": textwrap.dedent("""\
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
    """),
    "ZOD-002": textwrap.dedent("""\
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
    """),
    "ZOD-003": textwrap.dedent("""\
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
    """),
    "ZOD-004": textwrap.dedent("""\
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
    """),
    "ZOD-005": textwrap.dedent("""\
        import { test, expect } from "vitest";
        import { z, redactSensitiveFields } from "../index";

        test("redactSensitiveFields masks sensitive descriptions, arrays, and key names without mutating input", () => {
          const cfgSchema = z.object({
            host: z.string(),
            auth: z.object({
              apiKey: z.string(),
              publicId: z.string().describe("user token value"),
            }),
            tokens: z.array(z.object({ label: z.string(), secret: z.string() })),
            notes: z.array(z.string().describe("secret code")),
          });
          const raw = {
            host: "localhost",
            auth: { apiKey: "sk-123456", publicId: "tok-999" },
            tokens: [{ label: "primary", secret: "topsecret" }],
            notes: ["internal-code"],
          };
          const out = redactSensitiveFields(cfgSchema, raw, "[MASK]");
          expect(out.host).toBe("localhost");
          expect(out.auth.apiKey).toBe("[MASK]");
          expect(out.auth.publicId).toBe("[MASK]");
          expect(out.tokens[0]).toEqual({ label: "primary", secret: "[MASK]" });
          expect(out.notes).toEqual(["[MASK]"]);
          expect(raw.auth.apiKey).toBe("sk-123456");
        });
    """),
}


# ===========================================================================
# JSONCPP (C++11 / CMake + CTest) — 5 Distinct Tasks, Modules, & Feature Tests
# ===========================================================================

JSONCPP_TASK_TEMPLATES: list[dict] = [
    {
        "task_id": "JSONCPP-001",
        "title": "RFC 6901 JSON Pointer Lookup and Mutation",
        "description": (
            "JsonCpp currently supports `Json::Path` dot-notation queries (`%.key`), but lacks standard "
            "RFC 6901 slash-delimited JSON Pointer resolution with `~1` (`/`) and `~0` (`~`) unescaping.\n\n"
            "Implement `include/json/pointer.h` + `src/lib_json/json_pointer.cpp` (included from `json/json.h`):\n"
            "  - `Json::resolvePointer(const Value& root, const String& pointer, Value const*& out)` resolves "
            "empty `\"\"` to root and `/segment/0` tokens with RFC 6901 `~1`/`~0` unescaping.\n"
            "  - `Json::setPointer(Value& root, const String& pointer, const Value& value)` sets object members "
            "or existing/appendable array indices cleanly, returning `false` on malformed pointers."
        ),
        "feature_area": "rfc6901 json pointer navigation",
        "extension_point": "include.json.value.Exception",
        "acceptance_criteria": [
            "Empty pointer '' resolves to root and rejects non-slash non-empty pointers cleanly",
            "Escaped segments '~1' and '~0' unescape to '/' and '~' without ordering bugs",
            "Array index segments index bounds safely and support setPointer writes",
        ],
        "test_strategy": "Compile standalone C++ test linked to JsonCpp exercising RFC 6901 vectors, escapes, and mutation.",
        "target_modules": ["include/json/pointer.h", "src/lib_json/json_pointer.cpp"],
        "target_signatures": [],
        "feature_keywords": ["resolvePointer", "setPointer"],
        "feature_symbols": ["resolvePointer", "setPointer"],
        "difficulty": "medium",
        "estimated_loc": 130,
    },
    {
        "task_id": "JSONCPP-002",
        "title": "Deterministic Canonical JSON Serializer",
        "description": (
            "JsonCpp's existing `FastWriter` and `StreamWriterBuilder` serialize objects without configurable "
            "normalized compact canonicalization guarantees across nested object/array structures.\n\n"
            "Implement `include/json/canonical_writer.h` + `src/lib_json/json_canonical_writer.cpp` "
            "(included from `json/json.h`):\n"
            "  - `Json::CanonicalWriter` with `String write(const Value& root) const` and "
            "`bool escapeUnicode() const` produces single-line deterministic output with sorted object keys, "
            "minimal JSON string escaping, and no extraneous whitespace."
        ),
        "feature_area": "canonical serialization",
        "extension_point": "include.json.writer.StreamWriterBuilder",
        "acceptance_criteria": [
            "Object keys are emitted deterministically in sorted lexicographic order at every depth",
            "Strings escape quotes, backslashes, and control characters per RFC 8259",
            "Booleans, null, integers, reals, and nested arrays serialize compactly without whitespace",
        ],
        "test_strategy": "Compile C++ feature tests comparing insertion-order-independent canonical outputs.",
        "target_modules": ["include/json/canonical_writer.h", "src/lib_json/json_canonical_writer.cpp"],
        "target_signatures": [],
        "feature_keywords": ["CanonicalWriter", "writeCanonical"],
        "feature_symbols": ["CanonicalWriter", "writeCanonical"],
        "difficulty": "medium",
        "estimated_loc": 120,
    },
    {
        "task_id": "JSONCPP-003",
        "title": "RFC 7396 JSON Merge Patch Diff and Apply",
        "description": (
            "JsonCpp builds and parses JSON values independently, with no built-in RFC 7396 merge patch "
            "applicator or generator for updating configuration trees.\n\n"
            "Implement `include/json/diff_merge.h` + `src/lib_json/json_diff_merge.cpp` (included from `json/json.h`):\n"
            "  - `Json::applyMergePatch(Value& target, const Value& patch)` applies RFC 7396 semantics "
            "(null removes object keys, nested objects merge recursively, arrays/scalars replace cleanly).\n"
            "  - `Json::computeMergePatch(const Value& source, const Value& target)` derives the minimal merge patch."
        ),
        "feature_area": "rfc7396 merge patch & diff",
        "extension_point": "include.json.reader.CharReaderBuilder",
        "acceptance_criteria": [
            "applyMergePatch merges nested object keys recursively and deletes keys mapped to Json::nullValue",
            "Non-object patch replaces target value completely",
            "computeMergePatch emits null removals for deleted keys and round-trips via applyMergePatch",
        ],
        "test_strategy": "Compile C++ feature test verifying RFC 7396 test vectors and round-trip compute+apply equivalence.",
        "target_modules": ["include/json/diff_merge.h", "src/lib_json/json_diff_merge.cpp"],
        "target_signatures": [],
        "feature_keywords": ["applyMergePatch", "computeMergePatch"],
        "feature_symbols": ["applyMergePatch", "computeMergePatch"],
        "difficulty": "medium",
        "estimated_loc": 110,
    },
    {
        "task_id": "JSONCPP-004",
        "title": "Hierarchical Json::Value Key Flattening",
        "description": (
            "Deeply nested `Json::Value` configurations often need flat key-value maps for environment overrides "
            "or diagnostics without writing ad-hoc recursive visitors.\n\n"
            "Implement `include/json/flatten.h` + `src/lib_json/json_flatten.cpp` (included from `json/json.h`):\n"
            "  - `Json::flattenJson(const Value& root, const String& separator = \".\")` returns "
            "`std::map<String, Value>` mapping scalar leaf nodes cleanly (`a.b`, `arr[0].id`).\n"
            "  - `Json::countJsonLeaves(const Value& root)` counts primitive/empty container leaves cleanly."
        ),
        "feature_area": "tree flattening & leaf metrics",
        "extension_point": "include.json.value.ValueIteratorBase",
        "acceptance_criteria": [
            "Nested objects flatten into separator-delimited keys preserving scalar Value types",
            "Arrays flatten with bracketed integer indices ('items[0].name')",
            "Empty objects/arrays are handled safely without dropping entries or infinite recursion",
        ],
        "test_strategy": "Compile C++ feature test flattening nested objects, arrays, and empty containers.",
        "target_modules": ["include/json/flatten.h", "src/lib_json/json_flatten.cpp"],
        "target_signatures": [],
        "feature_keywords": ["flattenJson", "countJsonLeaves"],
        "feature_symbols": ["flattenJson", "countJsonLeaves"],
        "difficulty": "easy",
        "estimated_loc": 95,
    },
    {
        "task_id": "JSONCPP-005",
        "title": "Declarative Object Shape Validation",
        "description": (
            "JsonCpp provides `Value::isMember` and typed predicates (`isInt`, `isString`), but no declarative "
            "validator for verifying required fields, field `ValueType`, and unexpected-key policies in one pass.\n\n"
            "Implement `include/json/validator.h` + `src/lib_json/json_validator.cpp` (included from `json/json.h`):\n"
            "  - `Json::SchemaFieldRule` describes `{ name, expectedType, required }`.\n"
            "  - `Json::JsonShapeValidator::validate(const Value& doc, const std::vector<SchemaFieldRule>& rules, "
            "bool strictUnknownKeys = false)` checks root objecthood, missing required keys, type compatibility, "
            "and returns a structured vector of human-readable error strings."
        ),
        "feature_area": "declarative object schema validation",
        "extension_point": "include.json.writer.StreamWriter",
        "acceptance_criteria": [
            "Non-object inputs report an explicit error when rules are provided",
            "Missing required keys and mismatched ValueTypes (allowing int->real widening optionally) report exact field names",
            "strictUnknownKeys=true flags keys absent from the declared SchemaFieldRule list",
        ],
        "test_strategy": "Compile C++ feature test covering valid payloads, missing required keys, wrong types, and strict mode.",
        "target_modules": ["include/json/validator.h", "src/lib_json/json_validator.cpp"],
        "target_signatures": [],
        "feature_keywords": ["SchemaFieldRule", "JsonShapeValidator"],
        "feature_symbols": ["SchemaFieldRule", "JsonShapeValidator"],
        "difficulty": "medium",
        "estimated_loc": 105,
    },
]

JSONCPP_NEW_FILES: dict[str, dict[str, str]] = {
    "JSONCPP-001": {
        "include/json/pointer.h": textwrap.dedent("""\
            #ifndef JSON_POINTER_H_INCLUDED
            #define JSON_POINTER_H_INCLUDED

            #if !defined(JSON_IS_AMALGAMATION)
            #include "value.h"
            #endif

            namespace Json {

            bool JSON_API resolvePointer(const Value& root, const String& pointer,
                                       Value const*& out);

            bool JSON_API setPointer(Value& root, const String& pointer,
                                   const Value& value);

            } // namespace Json

            #endif // JSON_POINTER_H_INCLUDED
        """),
        "src/lib_json/json_pointer.cpp": textwrap.dedent("""\
            #include <json/pointer.h>
            #include <cctype>
            #include <vector>

            namespace Json {
            namespace {

            bool unescapeToken(const String& raw, String& out) {
              out.clear();
              for (std::size_t i = 0; i < raw.size(); ++i) {
                if (raw[i] == '~') {
                  if (i + 1 == raw.size()) return false;
                  if (raw[i + 1] == '0') {
                    out.push_back('~');
                    ++i;
                  } else if (raw[i + 1] == '1') {
                    out.push_back('/');
                    ++i;
                  } else {
                    return false;
                  }
                } else {
                  out.push_back(raw[i]);
                }
              }
              return true;
            }

            bool splitPointerTokens(const String& pointer, std::vector<String>& tokens) {
              tokens.clear();
              if (pointer.empty()) return true;
              if (pointer[0] != '/') return false;
              std::size_t pos = 1;
              while (pos <= pointer.size()) {
                std::size_t next = pointer.find('/', pos);
                String raw = (next == String::npos)
                    ? pointer.substr(pos)
                    : pointer.substr(pos, next - pos);
                String unescaped;
                if (!unescapeToken(raw, unescaped)) return false;
                tokens.push_back(unescaped);
                if (next == String::npos) break;
                pos = next + 1;
              }
              return true;
            }

            bool parseArrayIndex(const String& token, ArrayIndex& idx) {
              if (token.empty()) return false;
              if (token.size() > 1 && token[0] == '0') return false;
              unsigned long acc = 0;
              for (char ch : token) {
                if (!std::isdigit(static_cast<unsigned char>(ch))) return false;
                acc = acc * 10UL + static_cast<unsigned long>(ch - '0');
                if (acc > 1000000000UL) return false;
              }
              idx = static_cast<ArrayIndex>(acc);
              return true;
            }

            } // namespace

            bool resolvePointer(const Value& root, const String& pointer, Value const*& out) {
              if (pointer.empty()) {
                out = &root;
                return true;
              }
              std::vector<String> tokens;
              if (!splitPointerTokens(pointer, tokens)) return false;

              Value const* cur = &root;
              for (const String& tok : tokens) {
                if (cur->isObject()) {
                  Value const* found = cur->find(tok.data(), tok.data() + tok.size());
                  if (!found) return false;
                  cur = found;
                } else if (cur->isArray()) {
                  ArrayIndex idx = 0;
                  if (!parseArrayIndex(tok, idx) || idx >= cur->size()) return false;
                  cur = &((*cur)[idx]);
                } else {
                  return false;
                }
              }
              out = cur;
              return true;
            }

            bool setPointer(Value& root, const String& pointer, const Value& value) {
              if (pointer.empty()) {
                root = value;
                return true;
              }
              std::vector<String> tokens;
              if (!splitPointerTokens(pointer, tokens) || tokens.empty()) return false;

              Value* cur = &root;
              for (std::size_t i = 0; i + 1 < tokens.size(); ++i) {
                const String& tok = tokens[i];
                if (cur->isNull()) {
                  *cur = Value(objectValue);
                }
                if (cur->isObject()) {
                  cur = &((*cur)[tok]);
                } else if (cur->isArray()) {
                  ArrayIndex idx = 0;
                  if (!parseArrayIndex(tok, idx) || idx >= cur->size()) return false;
                  cur = &((*cur)[idx]);
                } else {
                  return false;
                }
              }

              const String& last = tokens.back();
              if (cur->isNull()) {
                *cur = Value(objectValue);
              }
              if (cur->isObject()) {
                (*cur)[last] = value;
                return true;
              }
              if (cur->isArray()) {
                if (last == "-") {
                  cur->append(value);
                  return true;
                }
                ArrayIndex idx = 0;
                if (!parseArrayIndex(last, idx) || idx > cur->size()) return false;
                (*cur)[idx] = value;
                return true;
              }
              return false;
            }

            } // namespace Json
        """),
    },
    "JSONCPP-002": {
        "include/json/canonical_writer.h": textwrap.dedent("""\
            #ifndef JSON_CANONICAL_WRITER_H_INCLUDED
            #define JSON_CANONICAL_WRITER_H_INCLUDED

            #if !defined(JSON_IS_AMALGAMATION)
            #include "value.h"
            #endif

            namespace Json {

            class JSON_API CanonicalWriter {
            public:
              explicit CanonicalWriter(bool uppercaseHex = false);
              String write(const Value& root) const;
              bool uppercaseHex() const { return uppercaseHex_; }

            private:
              bool uppercaseHex_;
              void writeValue(const Value& val, String& out) const;
              void writeString(const String& str, String& out) const;
            };

            String JSON_API writeCanonical(const Value& root);

            } // namespace Json

            #endif // JSON_CANONICAL_WRITER_H_INCLUDED
        """),
        "src/lib_json/json_canonical_writer.cpp": textwrap.dedent(r"""
            #include <json/canonical_writer.h>
            #include <json/writer.h>
            #include <algorithm>

            namespace Json {

            CanonicalWriter::CanonicalWriter(bool uppercaseHex)
                : uppercaseHex_(uppercaseHex) {}

            void CanonicalWriter::writeString(const String& str, String& out) const {
              out.push_back('"');
              const char* digits = uppercaseHex_ ? "0123456789ABCDEF" : "0123456789abcdef";
              for (unsigned char c : str) {
                switch (c) {
                  case '"': out += "\\\""; break;
                  case '\\': out += "\\\\"; break;
                  case '\b': out += "\\b"; break;
                  case '\f': out += "\\f"; break;
                  case '\n': out += "\\n"; break;
                  case '\r': out += "\\r"; break;
                  case '\t': out += "\\t"; break;
                  default:
                    if (c < 0x20) {
                      out += "\\u00";
                      out.push_back(digits[(c >> 4) & 0xF]);
                      out.push_back(digits[c & 0xF]);
                    } else {
                      out.push_back(static_cast<char>(c));
                    }
                }
              }
              out.push_back('"');
            }

            void CanonicalWriter::writeValue(const Value& val, String& out) const {
              switch (val.type()) {
                case nullValue:
                  out += "null";
                  break;
                case intValue:
                  out += valueToString(val.asLargestInt());
                  break;
                case uintValue:
                  out += valueToString(val.asLargestUInt());
                  break;
                case realValue:
                  out += valueToString(val.asDouble());
                  break;
                case booleanValue:
                  out += (val.asBool() ? "true" : "false");
                  break;
                case stringValue:
                  writeString(val.asString(), out);
                  break;
                case arrayValue: {
                  out.push_back('[');
                  for (ArrayIndex i = 0; i < val.size(); ++i) {
                    if (i > 0) out.push_back(',');
                    writeValue(val[i], out);
                  }
                  out.push_back(']');
                  break;
                }
                case objectValue: {
                  Value::Members keys = val.getMemberNames();
                  std::sort(keys.begin(), keys.end());
                  out.push_back('{');
                  for (std::size_t i = 0; i < keys.size(); ++i) {
                    if (i > 0) out.push_back(',');
                    writeString(keys[i], out);
                    out.push_back(':');
                    writeValue(val[keys[i]], out);
                  }
                  out.push_back('}');
                  break;
                }
              }
            }

            String CanonicalWriter::write(const Value& root) const {
              String out;
              writeValue(root, out);
              return out;
            }

            String writeCanonical(const Value& root) {
              CanonicalWriter writer;
              return writer.write(root);
            }

            } // namespace Json
        """),
    },
    "JSONCPP-003": {
        "include/json/diff_merge.h": textwrap.dedent("""\
            #ifndef JSON_DIFF_MERGE_H_INCLUDED
            #define JSON_DIFF_MERGE_H_INCLUDED

            #if !defined(JSON_IS_AMALGAMATION)
            #include "value.h"
            #endif

            namespace Json {

            void JSON_API applyMergePatch(Value& target, const Value& patch);
            Value JSON_API computeMergePatch(const Value& source, const Value& target);

            } // namespace Json

            #endif // JSON_DIFF_MERGE_H_INCLUDED
        """),
        "src/lib_json/json_diff_merge.cpp": textwrap.dedent("""\
            #include <json/diff_merge.h>

            namespace Json {

            void applyMergePatch(Value& target, const Value& patch) {
              if (!patch.isObject()) {
                target = patch;
                return;
              }
              if (!target.isObject()) {
                target = Value(objectValue);
              }
              for (const String& key : patch.getMemberNames()) {
                const Value& pval = patch[key];
                if (pval.isNull()) {
                  target.removeMember(key);
                } else {
                  applyMergePatch(target[key], pval);
                }
              }
            }

            Value computeMergePatch(const Value& source, const Value& target) {
              if (!source.isObject() || !target.isObject()) {
                return target;
              }
              Value patch(objectValue);
              for (const String& key : source.getMemberNames()) {
                if (!target.isMember(key)) {
                  patch[key] = Value(nullValue);
                } else if (source[key] != target[key]) {
                  patch[key] = computeMergePatch(source[key], target[key]);
                }
              }
              for (const String& key : target.getMemberNames()) {
                if (!source.isMember(key)) {
                  patch[key] = target[key];
                }
              }
              return patch;
            }

            } // namespace Json
        """),
    },
    "JSONCPP-004": {
        "include/json/flatten.h": textwrap.dedent("""\
            #ifndef JSON_FLATTEN_H_INCLUDED
            #define JSON_FLATTEN_H_INCLUDED

            #if !defined(JSON_IS_AMALGAMATION)
            #include "value.h"
            #endif
            #include <map>

            namespace Json {

            std::map<String, Value> JSON_API flattenJson(
                const Value& root, const String& separator = ".");

            std::size_t JSON_API countJsonLeaves(const Value& root);

            } // namespace Json

            #endif // JSON_FLATTEN_H_INCLUDED
        """),
        "src/lib_json/json_flatten.cpp": textwrap.dedent("""\
            #include <json/flatten.h>
            #include <sstream>

            namespace Json {
            namespace {

            void walkFlatten(
                const Value& node,
                const String& prefix,
                const String& sep,
                std::map<String, Value>& out) {
              if (node.isObject()) {
                if (node.empty() && !prefix.empty()) {
                  out[prefix] = node;
                  return;
                }
                for (const String& key : node.getMemberNames()) {
                  String next = prefix.empty() ? key : (prefix + sep + key);
                  walkFlatten(node[key], next, sep, out);
                }
                return;
              }
              if (node.isArray()) {
                if (node.empty() && !prefix.empty()) {
                  out[prefix] = node;
                  return;
                }
                for (ArrayIndex i = 0; i < node.size(); ++i) {
                  std::ostringstream oss;
                  oss << prefix << '[' << i << ']';
                  walkFlatten(node[i], oss.str(), sep, out);
                }
                return;
              }
              out[prefix.empty() ? String("<root>") : prefix] = node;
            }

            } // namespace

            std::map<String, Value> flattenJson(const Value& root, const String& separator) {
              std::map<String, Value> result;
              walkFlatten(root, "", separator, result);
              return result;
            }

            std::size_t countJsonLeaves(const Value& root) {
              if (root.isObject() && !root.empty()) {
                std::size_t total = 0;
                for (const String& k : root.getMemberNames()) {
                  total += countJsonLeaves(root[k]);
                }
                return total;
              }
              if (root.isArray() && !root.empty()) {
                std::size_t total = 0;
                for (ArrayIndex i = 0; i < root.size(); ++i) {
                  total += countJsonLeaves(root[i]);
                }
                return total;
              }
              return 1;
            }

            } // namespace Json
        """),
    },
    "JSONCPP-005": {
        "include/json/validator.h": textwrap.dedent("""\
            #ifndef JSON_VALIDATOR_H_INCLUDED
            #define JSON_VALIDATOR_H_INCLUDED

            #if !defined(JSON_IS_AMALGAMATION)
            #include "value.h"
            #endif
            #include <vector>

            namespace Json {

            struct JSON_API SchemaFieldRule {
              String name;
              ValueType expectedType;
              bool required;
            };

            class JSON_API JsonShapeValidator {
            public:
              static std::vector<String> validate(
                  const Value& doc,
                  const std::vector<SchemaFieldRule>& rules,
                  bool strictUnknownKeys = false);
            };

            } // namespace Json

            #endif // JSON_VALIDATOR_H_INCLUDED
        """),
        "src/lib_json/json_validator.cpp": textwrap.dedent("""\
            #include <json/validator.h>
            #include <set>

            namespace Json {

            std::vector<String> JsonShapeValidator::validate(
                const Value& doc,
                const std::vector<SchemaFieldRule>& rules,
                bool strictUnknownKeys) {
              std::vector<String> errors;
              if (!doc.isObject()) {
                errors.push_back("Root value must be a JSON object");
                return errors;
              }
              std::set<String> declared;
              for (const SchemaFieldRule& rule : rules) {
                declared.insert(rule.name);
                if (!doc.isMember(rule.name)) {
                  if (rule.required) {
                    errors.push_back("Missing required key: " + rule.name);
                  }
                  continue;
                }
                const Value& val = doc[rule.name];
                if (val.type() != rule.expectedType) {
                  bool numericCompat = (rule.expectedType == realValue && (val.isInt() || val.isUInt()));
                  if (!numericCompat) {
                    errors.push_back("Type mismatch for key: " + rule.name);
                  }
                }
              }
              if (strictUnknownKeys) {
                for (const String& key : doc.getMemberNames()) {
                  if (declared.find(key) == declared.end()) {
                    errors.push_back("Unknown key in strict mode: " + key);
                  }
                }
              }
              return errors;
            }

            } // namespace Json
        """),
    },
}

JSONCPP_FEATURE_TESTS: dict[str, str] = {
    "JSONCPP-001": textwrap.dedent(r"""
        #include <json/json.h>
        #include <json/pointer.h>
        #include <cstdio>

        #define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

        int main() {
          Json::Value root;
          root["a"]["b/c"] = 42;
          root["t~key"]["items"][0] = "alpha";
          root["t~key"]["items"][1] = "beta";

          const Json::Value* out = nullptr;
          TF_CHECK(Json::resolvePointer(root, "", out) && out == &root);
          TF_CHECK(Json::resolvePointer(root, "/a/b~1c", out) && out->asInt() == 42);
          TF_CHECK(Json::resolvePointer(root, "/t~0key/items/1", out) && out->asString() == "beta");
          TF_CHECK(!Json::resolvePointer(root, "no-leading-slash", out));
          TF_CHECK(!Json::resolvePointer(root, "/t~0key/items/99", out));
          TF_CHECK(!Json::resolvePointer(root, "/a~", out));
          TF_CHECK(!Json::resolvePointer(root, "/missing/sub", out));

          TF_CHECK(Json::setPointer(root, "/a/nested", "ok"));
          TF_CHECK(Json::setPointer(root, "/t~0key/items/-", "gamma"));
          TF_CHECK(Json::resolvePointer(root, "/t~0key/items/2", out) && out->asString() == "gamma");
          TF_CHECK(!Json::setPointer(root, "/bad~2esc", 1));
          return 0;
        }
    """).lstrip("\n"),
    "JSONCPP-002": textwrap.dedent(r"""
        #include <json/json.h>
        #include <json/canonical_writer.h>
        #include <cstdio>

        #define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

        int main() {
          Json::Value a;
          a["z"] = 1;
          a["a"]["d"] = true;
          a["a"]["b"] = "line\nbreak";

          Json::Value b;
          b["a"]["b"] = "line\nbreak";
          b["a"]["d"] = true;
          b["z"] = 1;

          Json::CanonicalWriter cw;
          TF_CHECK(!cw.uppercaseHex());
          TF_CHECK(Json::writeCanonical(a) == Json::writeCanonical(b));
          TF_CHECK(Json::writeCanonical(a) == "{\"a\":{\"b\":\"line\\nbreak\",\"d\":true},\"z\":1}");

          Json::CanonicalWriter cwHex(true);
          TF_CHECK(cwHex.uppercaseHex());
          TF_CHECK(cwHex.write(Json::Value(std::string(1, static_cast<char>(0x1f)))) == "\"\\u001F\"");
          TF_CHECK(cw.write(Json::Value(std::string(1, static_cast<char>(0x1f)))) == "\"\\u001f\"");

          Json::Value arr(Json::arrayValue);
          arr.append(Json::Value::nullSingleton());
          arr.append(false);
          TF_CHECK(Json::writeCanonical(arr) == "[null,false]");
          return 0;
        }
    """).lstrip("\n"),
    "JSONCPP-003": textwrap.dedent(r"""
        #include <json/json.h>
        #include <json/diff_merge.h>
        #include <cstdio>

        #define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

        int main() {
          Json::Value src;
          src["title"] = "old";
          src["meta"]["author"] = "bob";
          src["meta"]["drop"] = "gone";

          Json::Value target;
          target["title"] = "new";
          target["meta"]["author"] = "bob";
          target["added"] = 99;

          Json::Value patch = Json::computeMergePatch(src, target);
          TF_CHECK(patch["title"].asString() == "new");
          TF_CHECK(patch["meta"].isMember("drop") && patch["meta"]["drop"].isNull());
          TF_CHECK(!patch["meta"].isMember("author"));
          TF_CHECK(patch["added"].asInt() == 99);

          Json::Value applied = src;
          Json::applyMergePatch(applied, patch);
          TF_CHECK(applied == target);

          Json::applyMergePatch(applied, Json::Value(42));
          TF_CHECK(applied.asInt() == 42);
          return 0;
        }
    """).lstrip("\n"),
    "JSONCPP-004": textwrap.dedent(r"""
        #include <json/json.h>
        #include <json/flatten.h>
        #include <cstdio>

        #define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

        int main() {
          Json::Value root;
          root["cfg"]["port"] = 8080;
          root["items"][0]["id"] = "x1";
          root["items"][1]["id"] = "x2";
          root["emptyObj"] = Json::Value(Json::objectValue);
          root["emptyArr"] = Json::Value(Json::arrayValue);

          std::map<Json::String, Json::Value> flat = Json::flattenJson(root);
          TF_CHECK(flat.at("cfg.port").asInt() == 8080);
          TF_CHECK(flat.at("items[0].id").asString() == "x1");
          TF_CHECK(flat.at("items[1].id").asString() == "x2");
          TF_CHECK(flat.at("emptyObj").isObject());
          TF_CHECK(flat.at("emptyArr").isArray());
          TF_CHECK(Json::flattenJson(Json::Value(Json::objectValue)).empty());
          TF_CHECK(Json::countJsonLeaves(root) == 5);
          return 0;
        }
    """).lstrip("\n"),
    "JSONCPP-005": textwrap.dedent(r"""
        #include <json/json.h>
        #include <json/validator.h>
        #include <cstdio>

        #define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

        int main() {
          std::vector<Json::SchemaFieldRule> rules = {
              {"host", Json::stringValue, true},
              {"port", Json::intValue, true},
              {"ratio", Json::realValue, false},
          };

          Json::Value good;
          good["host"] = "localhost";
          good["port"] = 8000;
          good["ratio"] = 2;
          TF_CHECK(Json::JsonShapeValidator::validate(good, rules, true).empty());

          Json::Value bad;
          bad["port"] = "not-int";
          bad["extra"] = 1;
          auto errs = Json::JsonShapeValidator::validate(bad, rules, true);
          TF_CHECK(errs.size() == 3);

          auto nonObjErrs = Json::JsonShapeValidator::validate(Json::Value(123), rules, false);
          TF_CHECK(nonObjErrs.size() == 1);
          return 0;
        }
    """).lstrip("\n"),
}

ALL_MULTILANG_MUTATION_TARGETS: dict[str, str] = {
    "ZOD-001": "src/fingerprint.ts",
    "ZOD-002": "src/helpers/errorFormatter.ts",
    "ZOD-003": "src/helpers/safeExtract.ts",
    "ZOD-004": "src/helpers/schemaInspector.ts",
    "ZOD-005": "src/helpers/redactSensitive.ts",
    "JSONCPP-001": "src/lib_json/json_pointer.cpp",
    "JSONCPP-002": "src/lib_json/json_canonical_writer.cpp",
    "JSONCPP-003": "src/lib_json/json_diff_merge.cpp",
    "JSONCPP-004": "src/lib_json/json_flatten.cpp",
    "JSONCPP-005": "src/lib_json/json_validator.cpp",
}
