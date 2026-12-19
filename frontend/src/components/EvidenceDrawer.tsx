import type { Citation, JobFit, SkillEvidence } from "../types";
import { Dialog } from "./Dialog";

export type DrawerModel =
  | {
      kind: "skill";
      jobTitle: string;
      polarity: "match" | "gap";
      evidence: SkillEvidence;
    }
  | {
      kind: "experience";
      job: JobFit;
    }
  | {
      kind: "citation";
      citation: Citation;
      sibling: Citation | null;
    };

type Props = {
  drawer: DrawerModel;
  onClose: () => void;
};

export function EvidenceDrawer({ drawer, onClose }: Props) {
  if (drawer.kind === "skill") {
    const { evidence, polarity, jobTitle } = drawer;
    return (
      <Dialog eyebrow={polarity === "match" ? "Skill you have" : "Skill to build"} title={evidence.name} wide onClose={onClose}>
        <p className="drawer-dek">
          <span className={`pill ${polarity}`}>{polarity === "match" ? "Found in your resume" : "Not found in your resume"}</span>
          <span>
            {jobTitle}
            {evidence.section ? ` · ${evidence.section}` : ""}
          </span>
        </p>
        <PassagePair
          left={{
            label: "Your resume",
            text:
              evidence.resume_excerpt ||
              "This skill does not appear in your resume. A gap means the word is missing, not that you lack the ability.",
            meta: evidence.resume_chunk_id,
            empty: !evidence.resume_excerpt,
          }}
          right={{
            label: "Job posting",
            text: evidence.job_excerpt || "No matching passage was saved from the posting.",
            meta: evidence.job_chunk_id,
            empty: !evidence.job_excerpt,
          }}
        />
      </Dialog>
    );
  }

  if (drawer.kind === "experience") {
    const { job } = drawer;
    const experience = job.experience;
    return (
      <Dialog eyebrow="Closest experience" title="How your experience lines up" wide onClose={onClose}>
        <p className="drawer-dek">{job.title}</p>
        {!experience ? (
          <p className="empty-note">No overlapping passages were found.</p>
        ) : (
          <>
            {experience.shared_terms.length > 0 && (
              <div className="shared">
                <span>Words both share:</span>
                <ul className="term-list">
                  {experience.shared_terms.map((term) => (
                    <li key={term}>{term}</li>
                  ))}
                </ul>
              </div>
            )}
            <PassagePair
              left={{ label: "Your resume", text: experience.resume_excerpt, meta: experience.resume_chunk_id }}
              right={{ label: "Job posting", text: experience.job_excerpt, meta: experience.job_chunk_id }}
            />
          </>
        )}
      </Dialog>
    );
  }

  const { citation, sibling } = drawer;
  const main = { label: labelFor(citation), text: citation.text, meta: metaFor(citation) };
  const other = sibling
    ? { label: labelFor(sibling), text: sibling.text, meta: metaFor(sibling) }
    : {
        label: citation.doc_type === "resume" ? "Job posting" : "Your resume",
        text: "This answer did not cite a passage from the other document. The claim is backed by the passage shown first.",
        meta: null,
        empty: true,
      };
  return (
    <Dialog eyebrow="Source" title={citation.title} wide onClose={onClose}>
      <p className="drawer-dek">The exact text the answer is based on.</p>
      <PassagePair left={main} right={other} />
    </Dialog>
  );
}

type Passage = { label: string; text: string; meta: string | null; empty?: boolean };

function PassagePair({ left, right }: { left: Passage; right: Passage }) {
  return (
    <div className="pair">
      {[left, right].map((passage, index) => (
        <figure key={index} className={passage.empty ? "is-empty" : undefined}>
          <figcaption>
            <strong>{passage.label}</strong>
            {passage.meta && <code>{passage.meta}</code>}
          </figcaption>
          <blockquote>{passage.text}</blockquote>
        </figure>
      ))}
    </div>
  );
}

function labelFor(citation: Citation): string {
  return citation.doc_type === "resume" ? "Your resume" : "Job posting";
}

function metaFor(citation: Citation): string {
  return `${citation.section} · ${citation.id}`;
}
