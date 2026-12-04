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
