import type { ChangeEvent, FormEvent } from "react";
import type { DocumentSummary } from "../types";
import { roleName, roleNumber, shortTitle } from "../lib/text";

type Props = {
  documents: DocumentSummary[];
  resumeSkills: string[];
  busy: boolean;
  onResume: (file: File) => void;
  onJobs: (files: File[]) => void;
  onPaste: (title: string, text: string) => void;
  onRemove: (id: string) => void;
  onSample: () => void;
  confirmingSample: boolean;
  onConfirmSample: () => void;
};

const ACCEPT = ".pdf,.docx,.txt,.md,.markdown";

export function Library({
  documents,
  resumeSkills,
  busy,
  onResume,
  onJobs,
  onPaste,
  onRemove,
  onSample,
  confirmingSample,
  onConfirmSample,
}: Props) {
  const resume = documents.find((doc) => doc.doc_type === "resume") ?? null;
  const jobs = documents.filter((doc) => doc.doc_type === "job");

  function pickResume(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) onResume(file);
  }

  function pickJobs(event: ChangeEvent<HTMLInputElement>) {
    const files = event.target.files ? Array.from(event.target.files) : [];
    event.target.value = "";
    if (files.length) onJobs(files);
  }

  function paste(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = String(data.get("text") || "").trim();
    const title = String(data.get("title") || "").trim();
    if (!text) return;
    event.currentTarget.reset();
    onPaste(title, text);
  }

  return (
    <aside className="library" aria-labelledby="library-title">
      <header className="panel-head">
        <p className="eyebrow">Documents</p>
        <h2 id="library-title">Your resume and roles</h2>
        <p className="muted small">PDF, Word (DOCX), TXT or Markdown. Scanned image PDFs can't be read.</p>
      </header>

      <p className="status-line" role="status">
        {busy ? (
          <>
            <span className="spinner" aria-hidden="true" /> Updating your documents…
          </>
        ) : null}
      </p>

      <section className="doc-block" aria-labelledby="resume-heading">
        <div className="doc-label">
          <h3 id="resume-heading">
            <span className="step" aria-hidden="true">1</span> Resume
          </h3>
          <FileButton label={resume ? "Replace" : "Upload"} srLabel={resume ? "Replace resume" : "Upload resume"} onChange={pickResume} disabled={busy} />
        </div>
        {resume ? (
          <article className="doc-card">
            <h4>{resume.title}</h4>
            <p className="muted small clamp">{resume.preview}</p>
            {resumeSkills.length > 0 && (
              <p className="skill-line">
                <span className="muted">Skills found: </span>
                {resumeSkills.slice(0, 8).join(", ")}
                {resumeSkills.length > 8 ? ` +${resumeSkills.length - 8} more` : ""}
              </p>
            )}
            <button
              type="button"
              className="btn btn-danger-link"
              onClick={() => onRemove(resume.id)}
              disabled={busy}
            >
              Remove resume
            </button>
          </article>
        ) : (
          <p className="empty-note">No resume yet. Upload one to get scores.</p>
        )}
      </section>

      <section className="doc-block" aria-labelledby="jobs-heading">
        <div className="doc-label">
          <h3 id="jobs-heading">
            <span className="step" aria-hidden="true">2</span> Job postings
            {jobs.length > 0 && <span className="count"> ({jobs.length})</span>}
          </h3>
          <FileButton label="Upload" srLabel="Upload job postings" multiple onChange={pickJobs} disabled={busy} />
        </div>
        {jobs.length === 0 ? (
          <p className="empty-note">No job postings yet. Upload a file or paste the text below.</p>
        ) : (
          <ol className="job-list">
            {jobs.map((job, index) => (
              <li key={job.id}>
                <div>
                  <span className="eyebrow">{roleNumber(index)}</span>
                  <strong>{shortTitle(job.title)}</strong>
                  <span className="muted small">{roleName(job.title)}</span>
                </div>
                <button
                  type="button"
                  className="btn btn-danger-link"
                  onClick={() => onRemove(job.id)}
                  disabled={busy}
                  aria-label={`Remove ${job.title}`}
                >
                  Remove
                </button>
              </li>
            ))}
          </ol>
        )}
        <details className="paste" open={jobs.length === 0}>
          <summary>Paste a job posting instead</summary>
          <form onSubmit={paste}>
            <label htmlFor="paste-title">Title (optional)</label>
            <input id="paste-title" name="title" placeholder="Acme - Data Engineer" disabled={busy} />
            <label htmlFor="paste-text">Job description</label>
            <textarea
              id="paste-text"
              name="text"
              rows={5}
              required
              placeholder="Paste the full posting. Headings like “Requirements” help."
              disabled={busy}
            />
            <button type="submit" className="btn btn-primary" disabled={busy}>
              Add posting
            </button>
          </form>
        </details>
      </section>

      <footer className="sample-row">
        {confirmingSample ? (
          <div role="group" aria-label="Confirm sample documents">
            <p className="small">This replaces your documents with a sample resume and three postings.</p>
            <div className="row">
              <button type="button" className="btn btn-primary btn-small" onClick={onSample} disabled={busy}>
                Yes, replace
              </button>
              <button type="button" className="btn btn-quiet btn-small" onClick={onConfirmSample} disabled={busy}>
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <button type="button" className="btn btn-link" onClick={onConfirmSample} disabled={busy}>
            Load sample documents
          </button>
        )}
      </footer>
    </aside>
  );
}

function FileButton({
  label,
  srLabel,
  multiple = false,
  disabled,
  onChange,
}: {
  label: string;
  srLabel: string;
  multiple?: boolean;
  disabled: boolean;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
}) {
  return (
    <label className={disabled ? "btn btn-secondary btn-small file-btn is-disabled" : "btn btn-secondary btn-small file-btn"}>
      <span aria-hidden="true">{label}</span>
      <input
        type="file"
        accept={ACCEPT}
        multiple={multiple}
        onChange={onChange}
        disabled={disabled}
        aria-label={srLabel}
      />
    </label>
  );
}
