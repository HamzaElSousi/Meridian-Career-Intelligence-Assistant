import type { ChatResult, MetricsSnapshot, Workspace } from "./types";

async function parse<T>(response: Response): Promise<T> {
  const payload = (await response.json().catch(() => ({}))) as { detail?: string };
  if (!response.ok) {
    throw new Error(payload.detail || `Request failed (${response.status})`);
  }
  return payload as T;
}

export function getWorkspace(): Promise<Workspace> {
  return fetch("/api/workspace").then((response) => parse<Workspace>(response));
}

export function getMetrics(): Promise<MetricsSnapshot> {
  return fetch("/metrics").then((response) => parse<MetricsSnapshot>(response));
}

export function reloadSample(): Promise<Workspace> {
  return fetch("/api/workspace/sample", { method: "POST" }).then((response) =>
    parse<Workspace>(response),
  );
}

export function pasteJob(text: string, title: string): Promise<void> {
  return fetch("/api/jobs/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, title: title || null }),
  }).then((response) => parse(response));
}

export function upload(path: string, file: File, title?: string): Promise<void> {
  const body = new FormData();
  body.append("file", file);
  if (title) body.append("title", title);
  return fetch(path, { method: "POST", body }).then((response) => parse(response));
}

export function removeDocument(id: string): Promise<void> {
  return fetch(`/api/documents/${id}`, { method: "DELETE" }).then((response) => parse(response));
}

export function ask(question: string, jobId: string | null): Promise<ChatResult> {
  return fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, job_id: jobId }),
  }).then((response) => parse<ChatResult>(response));
}
