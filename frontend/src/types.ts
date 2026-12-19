export type DocumentSummary = {
  id: string;
  doc_type: "resume" | "job";
  title: string;
  filename: string;
  created_at: string;
  preview: string;
};

export type SkillEvidence = {
  name: string;
  section: string | null;
  resume_chunk_id: string | null;
  resume_excerpt: string | null;
  job_chunk_id: string | null;
  job_excerpt: string | null;
};

export type ExperienceAlignment = {
  shared_terms: string[];
  resume_excerpt: string;
  resume_chunk_id: string;
  job_excerpt: string;
  job_chunk_id: string;
  score: number;
};

export type JobFit = {
  job_id: string;
  title: string;
  filename: string;
  overall: number;
  skill_coverage: number;
  experience_alignment: number;
  matched: SkillEvidence[];
  gaps: SkillEvidence[];
  extras: string[];
  experience: ExperienceAlignment | null;
};

export type Workspace = {
  provider: { name: string; model: string | null };
  documents: DocumentSummary[];
  resume_skills: string[];
  matrix: JobFit[];
  chunk_count: number;
};

export type Citation = {
  id: string;
  document_id: string;
  doc_type: "resume" | "job";
  job_id: string | null;
  section: string;
  title: string;
  ordinal: number;
  text: string;
};

export type RetrievalHit = {
  id: string;
  score: number;
  bm25: number;
  vector: number;
  section: string;
  doc_type: "resume" | "job";
  title: string;
  preview: string;
};

export type ChatResult = {
  answer: string;
  warning: string | null;
  provider: string;
  model: string | null;
  intent: string;
  scope_job_id: string | null;
  grounding: { passed: boolean; issues: { sentence: string; problem: string }[] };
  citations: Citation[];
  retrieval: RetrievalHit[];
  timing: { retrieval_ms: number; llm_ms: number; total_ms: number };
};

export type MetricsSnapshot = {
  requests: number;
  chat_requests: number;
  retrieval_calls: number;
  retrieval_latency_ms_avg: number;
  llm_calls: number;
  llm_latency_ms_avg: number;
  prompt_tokens: number;
  completion_tokens: number;
  grounding_passes: number;
  grounding_failures: number;
  provider_errors: number;
  last_request_id: string;
  last_provider: string;
  last_intent: string;
  last_grounding_passed: boolean | null;
  last_retrieval: RetrievalHit[];
};
