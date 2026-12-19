import type { FormEvent, KeyboardEvent } from "react";
import { useEffect, useRef } from "react";
import type { ChatResult, Citation, JobFit } from "../types";
import { answerParts, providerLabel, roleName, roleNumber, shortTitle } from "../lib/text";

export type ThreadItem =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; result: ChatResult }
  | { id: string; role: "error"; text: string; question?: string; jobId?: string | null };

type Props = {
  jobs: JobFit[];
  scope: string | null;
  onScope: (jobId: string | null) => void;
  items: ThreadItem[];
  pending: boolean;
  onSend: (question: string, jobId: string | null) => void;
  onCite: (citation: Citation, result: ChatResult) => void;
  hasDocuments?: boolean;
};

export function ChatPanel({
  jobs,
  scope,
  onScope,
  items,
  pending,
  onSend,
  onCite,
  hasDocuments = true,
}: Props) {
  const listRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const scoped = jobs.find((job) => job.job_id === scope) ?? null;
  const prompts = suggestions(jobs, scoped);

  useEffect(() => {
    // Scroll to the newest question, so it stays visible above its answer.
    const node = listRef.current;
    if (!node) return;
    const questions = node.querySelectorAll<HTMLElement>(".msg-user");
    const target = questions[questions.length - 1] ?? (node.lastElementChild as HTMLElement | null);
    if (!target) return;
    node.scrollTop = Math.max(0, target.offsetTop - node.offsetTop - 4);
  }, [items, pending]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const question = String(data.get("question") || "").trim();
    if (!question || pending) return;
    event.currentTarget.reset();
    onSend(question, scope);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      formRef.current?.requestSubmit();
    }
  }

  return (
    <section className="chat" id="chat" aria-labelledby="chat-title" tabIndex={-1}>
      <header className="panel-head">
        <p className="eyebrow">Ask questions</p>
        <h2 id="chat-title">Ask about your fit</h2>
        <p className="muted small">
          Answers use only your resume and the job postings. Numbered links show the source.
        </p>
      </header>

      {jobs.length > 0 && (
        <div className="scope">
          <label htmlFor="scope">Ask about</label>
          <select
            id="scope"
            value={scope ?? ""}
            onChange={(event) => onScope(event.target.value || null)}
          >
            <option value="">All roles</option>
            {jobs.map((job, index) => (
              <option key={job.job_id} value={job.job_id}>
                {roleNumber(index)}: {shortTitle(job.title)}
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="thread" ref={listRef} aria-live="polite" aria-busy={pending}>
        {items.length === 0 && (
          <div className="empty-thread">
            {hasDocuments ? (
              <>
                <p>
                  <strong>No questions yet.</strong>{" "}
                  {prompts.length > 0
                    ? "Try one of these, or write your own below."
                    : "Add a job posting to get suggested questions, or ask about your resume below."}
                </p>
                {prompts.length > 0 && (
                  <ul className="prompts">
                    {prompts.map((prompt) => (
                      <li key={prompt}>
                        <button type="button" onClick={() => onSend(prompt, scope)} disabled={pending}>
                          {prompt}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            ) : (
              <p>
                <strong>Nothing to ask about yet.</strong> Add your resume and a job posting first.
              </p>
            )}
          </div>
        )}
        {items.map((item) => {
          if (item.role === "user") {
            return (
              <div key={item.id} className="msg msg-user">
                <span className="sr-only">You asked: </span>
                <p>{item.text}</p>
              </div>
            );
          }
          if (item.role === "error") {
            return (
              <div key={item.id} className="msg msg-error" role="alert">
                <p>
                  <strong>Couldn't get an answer.</strong> {item.text}
                </p>
                {item.question && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-small"
                    disabled={pending}
                    onClick={() => onSend(item.question as string, item.jobId ?? null)}
                  >
                    Try again
                  </button>
                )}
              </div>
            );
          }
          return <AssistantMessage key={item.id} result={item.result} onCite={onCite} />;
        })}
        {pending && (
          <div className="msg msg-pending" role="status">
            <span className="dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            Searching your documents…
          </div>
        )}
      </div>

      <form className="composer" onSubmit={submit} ref={formRef}>
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          id="question"
          name="question"
          rows={2}
          placeholder={
            scoped ? `Ask about ${roleName(scoped.title)}…` : "Ask about a skill, gap, or interview…"
          }
          aria-describedby="composer-hint"
          disabled={pending}
          onKeyDown={onKeyDown}
        />
        <button type="submit" className="btn btn-primary" disabled={pending}>
          {pending ? "Asking…" : "Ask"}
        </button>
        <p id="composer-hint" className="composer-hint">
          Enter to send · Shift+Enter for a new line
          {jobs.length > 1 && !scoped ? ' · To ask about one job, name it, like "Job 2"' : ""}
        </p>
      </form>
    </section>
  );
}

function AssistantMessage({
  result,
  onCite,
}: {
  result: ChatResult;
  onCite: (citation: Citation, result: ChatResult) => void;
}) {
  const byId = new Map(result.citations.map((citation) => [citation.id, citation]));
  const parts = answerParts(result.answer);
  const sources: { n: number; citation: Citation }[] = [];
  for (const part of parts) {
    if (part.type !== "cite") continue;
    const citation = byId.get(part.id);
    if (citation && !sources.some((source) => source.n === part.n)) {
      sources.push({ n: part.n, citation });
    }
  }

  return (
    <article className="msg msg-answer" aria-label="Answer">
      <div className="answer-meta">
        <span className={result.grounding.passed ? "badge ok" : "badge warn"}>
          <span aria-hidden="true">{result.grounding.passed ? "✓ " : "! "}</span>
          {result.grounding.passed ? "Backed by sources" : "Double-check this answer"}
        </span>
        <span className="muted">
          {providerLabel(result.provider, result.model)} ·{" "}
          {result.timing.total_ms < 1000
            ? `${Math.max(1, Math.round(result.timing.total_ms))} ms`
            : `${(result.timing.total_ms / 1000).toFixed(1)}s`}
        </span>
      </div>
      {result.warning && <p className="warning">{result.warning}</p>}
      <p className="answer-body">
        {parts.map((part, index) => {
          if (part.type === "text") return <span key={index}>{part.text}</span>;
          const citation = byId.get(part.id);
          return (
            <button
              key={`${part.id}-${index}`}
              type="button"
              className="cite"
              aria-label={`Source ${part.n}`}
              disabled={!citation}
              onClick={() => citation && onCite(citation, result)}
            >
              {part.n}
            </button>
          );
        })}
      </p>
      {!result.grounding.passed && result.grounding.issues.length > 0 && (
        <div className="issues">
          <p>Some sentences could not be matched to a source:</p>
          <ul>
            {result.grounding.issues.slice(0, 4).map((issue, index) => (
              <li key={index}>{issue.problem}</li>
            ))}
          </ul>
        </div>
      )}
      {sources.length > 0 && (
        <div className="sources">
          <h4>Sources</h4>
          <ol>
            {sources.map(({ n, citation }) => (
              <li key={n}>
                <button
                  type="button"
                  aria-label={`Open source ${n}: ${
                    citation.doc_type === "resume" ? "your resume" : shortTitle(citation.title)
                  }, ${citation.section} section`}
                  onClick={() => onCite(citation, result)}
                >
                  <span className="source-n" aria-hidden="true">
                    {n}
                  </span>
                  <span className="source-text">
                    <strong>
                      {citation.doc_type === "resume" ? "Your resume" : shortTitle(citation.title)}
                    </strong>
                    <span className="muted"> · {citation.section}</span>
                    <span className="source-snippet">{citation.text}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
    </article>
  );
}

function suggestions(jobs: JobFit[], scoped: JobFit | null): string[] {
  if (jobs.length === 0) return [];
  const job = scoped ?? jobs[0];
  const label = scoped ? job.title : roleNumber(jobs.indexOf(job));
  const base = [
    `What skills am I missing for ${label}?`,
    `How does my experience align with ${label}?`,
    `Generate targeted interview prep questions for ${label}`,
  ];
  if (!scoped && jobs.length > 1) {
    base.push("What skills am I missing across the uploaded roles?");
  }
  return base;
}
