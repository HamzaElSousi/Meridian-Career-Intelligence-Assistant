export type AnswerPart =
  | { type: "text"; text: string }
  | { type: "cite"; id: string; n: number };

export function answerParts(answer: string): AnswerPart[] {
  const pattern = /\[c:([^\]]+)\]/g;
  const parts: AnswerPart[] = [];
  const seen = new Map<string, number>();
  let last = 0;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(answer))) {
    if (match.index > last) {
      parts.push({ type: "text", text: answer.slice(last, match.index) });
    }
    const id = match[1];
    if (!seen.has(id)) seen.set(id, seen.size + 1);
    parts.push({ type: "cite", id, n: seen.get(id) ?? 0 });
    last = match.index + match[0].length;
  }
  if (last < answer.length) parts.push({ type: "text", text: answer.slice(last) });
  return parts;
}

export function scoreBand(score: number): "high" | "mid" | "low" {
  if (score >= 70) return "high";
  if (score >= 45) return "mid";
  return "low";
}

export function fitLabel(score: number): string {
  const band = scoreBand(score);
  if (band === "high") return "Strong match";
  if (band === "mid") return "Partial match";
  return "Weak match";
}

// "Job 2" matches how the backend reads a job number in a question.
export function roleNumber(index: number): string {
  return `Job ${index + 1}`;
}

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

// Splits "Company - Role" titles. Accepts an em dash (spaced or not), or a spaced
// en dash or hyphen, so uploaded titles in any of these styles still read well.
// A hyphen inside a word, as in "Full-Stack", is not a separator.
const TITLE_SEPARATOR = /\s*\u2014\s*|\s+[\u2013-]\s+/;

function splitTitle(title: string): [string, string | null] {
  const match = TITLE_SEPARATOR.exec(title);
  if (!match) return [title.trim(), null];
  const head = title.slice(0, match.index).trim();
  const rest = title.slice(match.index + match[0].length).trim();
  return [head || title.trim(), rest || null];
}

export function shortTitle(title: string): string {
  return splitTitle(title)[0];
}

export function roleName(title: string): string {
  return splitTitle(title)[1] ?? title.trim();
}

export function providerLabel(name: string, model: string | null): string {
  if (name === "local") return "Built-in (offline)";
  if (model) return `${name} · ${model}`;
  return name;
}
