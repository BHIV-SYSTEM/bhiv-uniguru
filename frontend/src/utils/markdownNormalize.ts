/**
 * Utilities for normalizing LaTeX delimiters (\(...\) / \[...\]) and
 * stabilizing incomplete Markdown/code/math blocks during SSE streaming.
 */

/**
 * Convert LaTeX delimiters `\(...\)` -> `$...$` and `\[...\]` -> `$$...$$`
 * outside fenced code blocks and inline code spans.
 */
export function normalizeLatexDelimiters(input: string): string {
  if (!input) return "";

  // Split by fenced code blocks (```...```) and inline code (`...`) so we never alter code
  const segments = input.split(/(```[\s\S]*?```|`[^`\n]+`)/g);

  return segments
    .map((seg, idx) => {
      // Odd indices are code blocks / inline code matched by the capturing group
      if (idx % 2 === 1) {
        return seg;
      }

      // Convert display math \[ ... \] -> \n$$\n...\n$$\n
      let out = seg.replace(/(^|[^\\])\\\[([\s\S]*?)\\\]/g, (_m, prefix, inner) => {
        const trimmed = String(inner).trim();
        return `${prefix}\n$$\n${trimmed}\n$$\n`;
      });

      // Convert inline math \( ... \) -> $...$
      out = out.replace(/(^|[^\\])\\\(([\s\S]*?)\\\)/g, (_m, prefix, inner) => {
        const trimmed = String(inner).trim();
        return `${prefix}$${trimmed}$`;
      });

      return out;
    })
    .join("");
}

/**
 * Stabilize partial/incomplete Markdown during streaming so an unclosed
 * fenced code block does not swallow subsequent text or crash the parser.
 */
export function stabilizeStreamingMarkdown(input: string, isStreaming = false): string {
  const normalized = normalizeLatexDelimiters(input);
  if (!isStreaming) {
    return normalized;
  }

  // Count triple-backtick fences at line starts
  const fenceMatches = normalized.match(/(^|\n)```/g);
  if (fenceMatches && fenceMatches.length % 2 === 1) {
    return `${normalized}\n\`\`\``;
  }

  return normalized;
}

/**
 * Validate external link hrefs to prevent javascript:/data: XSS injection.
 */
export function sanitizeHref(href?: string): string | null {
  if (!href) return null;
  const trimmed = href.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("#") || trimmed.startsWith("/")) {
    return trimmed;
  }
  try {
    const parsed = new URL(trimmed, "https://uniguru.local");
    if (parsed.protocol === "http:" || parsed.protocol === "https:" || parsed.protocol === "mailto:") {
      return trimmed;
    }
    return null;
  } catch {
    return null;
  }
}
