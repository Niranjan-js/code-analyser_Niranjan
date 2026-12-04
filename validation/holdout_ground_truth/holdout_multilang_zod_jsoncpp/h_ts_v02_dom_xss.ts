export function renderHtml(untrusted: string) {
  document.write(untrusted);
  return { dangerouslySetInnerHTML: { __html: untrusted } };
}
