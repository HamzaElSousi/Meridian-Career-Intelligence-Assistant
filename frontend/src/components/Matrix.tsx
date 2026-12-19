import { useState } from "react";
import type { JobFit, SkillEvidence } from "../types";
import { fitLabel, percent, roleName, roleNumber, scoreBand, shortTitle } from "../lib/text";

type Props = {
  jobs: JobFit[];
  hasResume?: boolean;
  postingCount?: number;
  busy?: boolean;
  onLoadSample?: () => void;
  onOpenSkill: (job: JobFit, evidence: SkillEvidence, polarity: "match" | "gap") => void;
  onOpenExperience: (job: JobFit) => void;
  onAsk: (job: JobFit, question: string) => void;
};

export function Matrix({
  jobs,
  hasResume = jobs.length > 0,
  postingCount = jobs.length,
  busy = false,
  onLoadSample,
  onOpenSkill,
  onOpenExperience,
  onAsk,
}: Props) {
  if (jobs.length === 0) {
    return (
      <EmptyFit
        hasResume={hasResume}
        postingCount={postingCount}
        busy={busy}
        onLoadSample={onLoadSample}
      />
    );
  }

  const best = jobs.reduce((top, job) => (job.overall > top.overall ? job : top), jobs[0]);

  return (
    <section className="fit" aria-labelledby="fit-title">
      <header className="section-head">
        <p className="eyebrow">Your fit</p>
        <h2 id="fit-title">How well you match each role</h2>
        {jobs.length > 1 && (
          <p className="lede">
            Best match: <strong>{shortTitle(best.title)}</strong> at {best.overall} out of 100.
          </p>
        )}
        <details className="explainer">
          <summary>How is the score worked out?</summary>
          <p>
            80% comes from the share of the posting's skills that appear in your resume. 20% comes
            from how much the wording of your experience overlaps with the posting. The score is
            calculated directly from the text; no AI model decides it.
          </p>
        </details>
      </header>
      <ol className="role-list">
        {jobs.map((job, index) => (
          <li key={job.job_id}>
            <JobCard
              job={job}
              index={index}
              onOpenSkill={onOpenSkill}
              onOpenExperience={onOpenExperience}
              onAsk={onAsk}
            />
          </li>
        ))}
      </ol>
    </section>
  );
}

function EmptyFit({
  hasResume,
  postingCount,
  busy,
  onLoadSample,
}: {
  hasResume: boolean;
  postingCount: number;
  busy: boolean;
  onLoadSample?: () => void;
}) {
  let title = "Add your resume and a job posting";
  let body = "Your match scores appear here once you have a resume and at least one job posting.";
  if (hasResume && postingCount === 0) {
    title = "Add a job posting";
    body = "Your resume is ready. Upload or paste a job posting to see how well you match it.";
  } else if (!hasResume && postingCount > 0) {
    title = "Add your resume";
    body = `You have ${postingCount} job posting${postingCount === 1 ? "" : "s"}. Upload your resume to score ${postingCount === 1 ? "it" : "them"}.`;
  }
  return (
    <section className="fit" aria-labelledby="fit-title">
      <p className="eyebrow">Your fit</p>
      <div className="empty-state">
        <h2 id="fit-title">{title}</h2>
        <p>{body}</p>
        <ol className="steps">
          <li className={hasResume ? "done" : undefined}>
            {hasResume ? "Resume added" : "Upload your resume in the Documents panel"}
          </li>
          <li className={postingCount > 0 ? "done" : undefined}>
            {postingCount > 0 ? "Job posting added" : "Upload or paste at least one job posting"}
          </li>
        </ol>
        {onLoadSample && !hasResume && postingCount === 0 && (
          <button type="button" className="btn btn-secondary" onClick={onLoadSample} disabled={busy}>
            Try it with sample documents
          </button>
        )}
      </div>
    </section>
  );
}

type CardProps = {
  job: JobFit;
  index: number;
  onOpenSkill: (job: JobFit, evidence: SkillEvidence, polarity: "match" | "gap") => void;
  onOpenExperience: (job: JobFit) => void;
  onAsk: (job: JobFit, question: string) => void;
};

export function JobCard({ job, index, onOpenSkill, onOpenExperience, onAsk }: CardProps) {
  const band = scoreBand(job.overall);
  const total = job.matched.length + job.gaps.length;
  const headingId = `role-${job.job_id}`;
  return (
    <article className="role-card" data-testid="job-card" aria-labelledby={headingId}>
      <header className="role-head">
        <div className="role-title">
          <p className="eyebrow">{roleNumber(index)}</p>
          <h3 id={headingId}>{shortTitle(job.title)}</h3>
          <p className="role-name">{roleName(job.title)}</p>
        </div>
        <div className={`score ${band}`}>
          <p className="score-value">
            <span className="sr-only">Overall score: </span>
            <span className="score-num">{job.overall}</span>
            <span className="score-max">/100</span>
          </p>
          <p className="score-label">{fitLabel(job.overall)}</p>
        </div>
      </header>
      <div className="meter" aria-hidden="true">
        <span className={band} style={{ width: `${job.overall}%` }} />
      </div>
      <dl className="facts">
        <div>
          <dt>Skills covered</dt>
          <dd>{total > 0 ? `${job.matched.length} of ${total}` : percent(job.skill_coverage)}</dd>
        </div>
        <div>
          <dt>Experience overlap</dt>
          <dd>{percent(job.experience_alignment)}</dd>
        </div>
      </dl>
      <SkillList
        title="Skills you have"
        empty="None of this posting's listed skills were found yet."
        items={job.matched}
        polarity="match"
        onOpen={(evidence) => onOpenSkill(job, evidence, "match")}
      />
      <SkillList
        title="Skills to build"
        empty="No missing skills found."
        items={job.gaps}
        polarity="gap"
        onOpen={(evidence) => onOpenSkill(job, evidence, "gap")}
      />
      <p className="hint">Select a skill to see the matching text from both documents.</p>
      <div className="card-actions">
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onAsk(job, `What skills am I missing for ${job.title}?`)}
        >
          Ask what's missing
        </button>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onAsk(job, `Generate targeted interview prep questions for ${job.title}`)}
        >
          Practice interview questions
        </button>
        {job.experience && (
          <button type="button" className="btn btn-link" onClick={() => onOpenExperience(job)}>
            Compare experience
          </button>
        )}
      </div>
    </article>
  );
}

const VISIBLE = 8;

function SkillList({
  title,
  empty,
  items,
  polarity,
  onOpen,
}: {
  title: string;
  empty: string;
  items: SkillEvidence[];
  polarity: "match" | "gap";
  onOpen: (evidence: SkillEvidence) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? items : items.slice(0, VISIBLE);
  const hidden = items.length - VISIBLE;
  return (
    <div className={`skills ${polarity}`}>
      <h4>
        <span className="skills-icon" aria-hidden="true">
          {polarity === "match" ? "✓" : "+"}
        </span>
        {title} <span className="count">({items.length})</span>
      </h4>
      {items.length === 0 ? (
        <p className="muted small">{empty}</p>
      ) : (
        <ul className="chips">
          {shown.map((item) => (
            <li key={item.name}>
              <button type="button" className={`chip ${polarity}`} onClick={() => onOpen(item)}>
                {item.name}
              </button>
            </li>
          ))}
          {hidden > 0 && (
            <li>
              <button
                type="button"
                className="chip more"
                aria-expanded={expanded}
                onClick={() => setExpanded((value) => !value)}
              >
                {expanded ? "Show fewer" : `Show ${hidden} more`}
              </button>
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
