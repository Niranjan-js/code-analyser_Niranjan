const SIGNING_SECRET = process.env.SIGNING_SECRET ?? "";
export function extractSlug(re: RegExp, raw: string): string | null {
  const m = re.exec(raw);
  return m ? m[0] : null;
}
