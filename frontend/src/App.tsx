import { useCallback, useEffect, useRef, useState } from "react";
import { ask, getMetrics, getWorkspace, pasteJob, reloadSample, removeDocument, upload } from "./api";
import { ChatPanel, type ThreadItem } from "./components/ChatPanel";
import { EvidenceDrawer, type DrawerModel } from "./components/EvidenceDrawer";
import { Library } from "./components/Library";
import { Matrix } from "./components/Matrix";
import { SignalsDrawer } from "./components/SignalsDrawer";
import { providerLabel } from "./lib/text";
import type { ChatResult, JobFit, MetricsSnapshot, SkillEvidence, Workspace } from "./types";

export function App() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(false);
  const [scope, setScope] = useState<string | null>(null);
  const [items, setItems] = useState<ThreadItem[]>([]);
  const [drawer, setDrawer] = useState<DrawerModel | null>(null);
  const [signalsOpen, setSignalsOpen] = useState(false);
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [last, setLast] = useState<ChatResult | null>(null);
  const [confirmingSample, setConfirmingSample] = useState(false);
  const seq = useRef(0);

  const refresh = useCallback(async () => {
    const next = await getWorkspace();
    setWorkspace(next);
    setLoadError(null);
    setScope((current) => {
      if (current && next.matrix.some((job) => job.job_id === current)) return current;
      return null;
    });
  }, []);

  const load = useCallback(() => {
    setLoadError(null);
    refresh().catch((err: Error) => setLoadError(err.message || "The server did not respond."));
  }, [refresh]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setDrawer(null);
      setSignalsOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function nextId() {
    seq.current += 1;
    return `m${seq.current}`;
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  async function send(question: string, jobId: string | null) {
    setItems((current) => [...current, { id: nextId(), role: "user", text: question }]);
    setPending(true);
    try {
      const result = await ask(question, jobId);
      setLast(result);
      setItems((current) => [...current, { id: nextId(), role: "assistant", result }]);
    } catch (err) {
      setItems((current) => [
        ...current,
        {
          id: nextId(),
          role: "error",
          text: err instanceof Error ? err.message : "The question failed.",
          question,
          jobId,
        },
      ]);
    } finally {
      setPending(false);
    }
  }

  function openSignals() {
    setDrawer(null);
    setSignalsOpen(true);
    getMetrics().then(setMetrics).catch(() => setMetrics(null));
  }

  function openSkill(job: JobFit, evidence: SkillEvidence, polarity: "match" | "gap") {
    setSignalsOpen(false);
    setDrawer({ kind: "skill", jobTitle: job.title, polarity, evidence });
  }

  function loadSample() {
    void run(async () => {
      await reloadSample();
      setConfirmingSample(false);
      setItems([]);
      setLast(null);
    });
  }

  const provider = workspace?.provider ?? { name: "local", model: null };
  const documents = workspace?.documents ?? [];
  const jobs = workspace?.matrix ?? [];
  const hasResume = documents.some((doc) => doc.doc_type === "resume");
  const postingCount = documents.filter((doc) => doc.doc_type === "job").length;

  return (
    <div className="app">
      {workspace && (
        <a className="skip" href="#chat">
          Skip to questions
        </a>
      )}
      <header className="topbar">
        <div className="brand">
          <Mark />
          <div>
            <h1>Meridian</h1>
            <p>See how your resume fits each job</p>
          </div>
        </div>
        <div className="top-actions">
          {workspace && (
            <span className="tag" title="What writes the answers">
              Answers: {providerLabel(provider.name, provider.model)}
            </span>
          )}
          <button type="button" className="btn btn-quiet" onClick={openSignals} disabled={!workspace}>
            Details
          </button>
        </div>
      </header>

      {error && (
        <div className="banner" role="alert">
          <p>
            <strong>That didn't work.</strong> {error}
          </p>
          <button type="button" className="btn btn-quiet btn-small" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      )}

      {!workspace ? (
        <main className="boot">
          {loadError ? (
            <div className="empty-state" role="alert">
              <h2>Couldn't load your workspace</h2>
              <p>{loadError}</p>
              <p className="muted small">Check that the Meridian server is running, then try again.</p>
              <button type="button" className="btn btn-primary" onClick={load}>
                Try again
              </button>
            </div>
          ) : (
            <div className="empty-state" role="status">
              <span className="spinner large" aria-hidden="true" />
              <p>Loading your workspace…</p>
            </div>
          )}
        </main>
      ) : (
        <div className="workspace">
          <Library
            documents={documents}
            resumeSkills={workspace.resume_skills}
            busy={busy}
            confirmingSample={confirmingSample}
            onConfirmSample={() => setConfirmingSample((value) => !value)}
            onResume={(file) => run(() => upload("/api/resume", file))}
            onJobs={(files) =>
              run(async () => {
                for (const file of files) await upload("/api/jobs", file);
              })
            }
            onPaste={(title, text) => run(() => pasteJob(text, title))}
            onRemove={(id) => run(() => removeDocument(id))}
            onSample={loadSample}
          />
          <main className="stage" aria-busy={busy}>
            <Matrix
              jobs={jobs}
              hasResume={hasResume}
              postingCount={postingCount}
              busy={busy}
              onLoadSample={loadSample}
              onOpenSkill={openSkill}
              onOpenExperience={(job) => {
                setSignalsOpen(false);
                setDrawer({ kind: "experience", job });
              }}
              onAsk={(job, question) => {
                setScope(job.job_id);
                void send(question, job.job_id);
                document.getElementById("chat")?.scrollIntoView({ block: "nearest" });
              }}
            />
          </main>
          <ChatPanel
            jobs={jobs}
            scope={scope}
            onScope={setScope}
            items={items}
            pending={pending}
            hasDocuments={documents.length > 0}
            onSend={(question, jobId) => void send(question, jobId)}
            onCite={(citation, result) => {
              const sibling =
                result.citations.find(
                  (item) => item.id !== citation.id && item.doc_type !== citation.doc_type,
                ) ?? null;
              setSignalsOpen(false);
              setDrawer({ kind: "citation", citation, sibling });
            }}
          />
        </div>
      )}
      {drawer && <EvidenceDrawer drawer={drawer} onClose={() => setDrawer(null)} />}
      {signalsOpen && (
        <SignalsDrawer
          metrics={metrics}
          last={last}
          providerName={provider.name}
          model={provider.model}
          chunkCount={workspace?.chunk_count ?? 0}
          onClose={() => setSignalsOpen(false)}
        />
      )}
    </div>
  );
}

function Mark() {
  return (
    <svg className="mark" viewBox="0 0 22 22" aria-hidden="true">
      <path d="M11 1.4 13.4 8.6 20.6 11 13.4 13.4 11 20.6 8.6 13.4 1.4 11 8.6 8.6Z" />
    </svg>
  );
}
