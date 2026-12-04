const headings = new Set([
  "definitions", "key points", "concept explanations", "light equation context",
  "source(s)", "authors", "domain", "ingestion date", "title",
]);

const fieldPattern = /^([A-Za-z][A-Za-z\s()/-]{1,40}):\s*(.*)$/;
const bulletPattern = /^[-*•]\s+/;
const formulaPattern = /\\sin|\\sqrt|O\([^)]*\)|\bQFT\b|amplitude|theta|\\theta/i;
const fencePattern = /^(`{3,}|~{3,})\s*([\w+-]*)$/;

type FenceCloser = { index: number; length: number };

function indexFenceEnds(lines: string[]) {
  const ends = new Map<number, { index: number; label: string }>();
  const backticks: FenceCloser[] = [];
  const tildes: FenceCloser[] = [];

  for (let index = lines.length - 1; index >= 0; index -= 1) {
    const match = fencePattern.exec(lines[index].trim());
    if (!match) continue;

    const [, fence, label] = match;
    const length = fence.length;
    const closers = fence[0] === "`" ? backticks : tildes;
    // Closers from the top are nearest first and strictly increase in length.
    // Each skipped closer has a distinct length below this opening run's length.
    let candidate = closers.length - 1;
    while (candidate >= 0 && closers[candidate].length < length) candidate -= 1;
    if (candidate >= 0) ends.set(index, { index: closers[candidate].index, label });

    // An unlabeled run can close earlier openings. A nearer closer of this
    // length (or longer) makes the shorter or equal distant ones irrelevant.
    if (!label) {
      while (closers.length && closers[closers.length - 1].length <= length) closers.pop();
      closers.push({ index, length });
    }
  }

  return ends;
}

function inline(text: string) {
  return text.split(/(`[^`\n]+`|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\))/gi).map((part, index) => {
    if (part.startsWith("`") && part.endsWith("`")) return <code key={index}>{part.slice(1, -1)}</code>;
    const match = /^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/i.exec(part);
    return match ? <a key={index} href={match[2]} target="_blank" rel="noopener noreferrer">{match[1]}</a> : part;
  });
}

function cells(line: string) {
  return line.trim().replace(/^\|/, "").replace(/(?<!\\)\|$/, "")
    .split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, "|"));
}

export default function ConversationText({ text }: { text: string }) {
  const lines = (text || "").split(/\r?\n/);
  const fenceEnds = indexFenceEnds(lines);
  const blocks = [];

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i].trim();
    if (!line) continue;

    const fenceEnd = fenceEnds.get(i);
    if (fenceEnd) {
      blocks.push(
        <div className="conversation-wide conversation-code" key={i}>
          <span>{fenceEnd.label || "Code"}</span>
          <pre tabIndex={0} aria-label="Code block"><code>{lines.slice(i + 1, fenceEnd.index).join("\n")}</code></pre>
        </div>
      );
      i = fenceEnd.index;
      continue;
    }

    if (line.includes("|") && lines[i + 1]?.includes("|")) {
      const columns = cells(line);
      const divider = cells(lines[i + 1]);
      if (columns.length > 1 && divider.length === columns.length && divider.every(cell => /^:?-{3,}:?$/.test(cell))) {
        const rows = [];
        let next = i + 2;
        while (lines[next]?.includes("|")) {
          const row = cells(lines[next]);
          if (row.length !== columns.length) break;
          rows.push(row);
          next += 1;
        }
        blocks.push(
          <div className="conversation-wide conversation-table" tabIndex={0} role="region" aria-label="Response table" key={i}>
            <table>
              <thead><tr>{columns.map((cell, index) => <th key={index} scope="col">{inline(cell)}</th>)}</tr></thead>
              <tbody>{rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{inline(cell)}</td>)}</tr>)}</tbody>
            </table>
          </div>
        );
        i = next - 1;
        continue;
      }
    }

    const heading = fieldPattern.exec(line);
    if (heading) {
      const label = heading[1].trim();
      const value = heading[2].trim();
      blocks.push(headings.has(label.toLowerCase()) && !value
        ? <h3 key={i}>{label}</h3>
        : <p key={i}><strong>{label}:</strong>{" "}{inline(value)}</p>);
    } else if (bulletPattern.test(line)) {
      const items = [];
      const start = i;
      while (i < lines.length && bulletPattern.test(lines[i].trim())) {
        const item = lines[i].trim().replace(bulletPattern, "");
        items.push(<li key={i} className={formulaPattern.test(item) ? "conversation-formula" : undefined}>{inline(item)}</li>);
        i += 1;
      }
      blocks.push(<ul key={start}>{items}</ul>);
      i -= 1;
    } else {
      blocks.push(<p key={i} className={formulaPattern.test(line) ? "conversation-formula" : undefined}>{inline(line)}</p>);
    }
  }

  return <div className="conversation-prose">{blocks}</div>;
}
