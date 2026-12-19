import type { ChatResult, MetricsSnapshot } from "../types";
import { providerLabel, shortTitle } from "../lib/text";
import { Dialog } from "./Dialog";

type Props = {
  metrics: MetricsSnapshot | null;
  last: ChatResult | null;
  providerName: string;
  model: string | null;
  chunkCount: number;
  onClose: () => void;
};

export function SignalsDrawer({ metrics, last, providerName, model, chunkCount, onClose }: Props) {
  const retrieval = last?.retrieval ?? metrics?.last_retrieval ?? [];
  const stats: [string, string | number][] = [
    ["Answer engine", providerLabel(providerName, model)],
    ["Text sections searched", chunkCount],
    ["Average search time", metrics ? `${metrics.retrieval_latency_ms_avg} ms` : "N/A"],
    ["Average model time", metrics ? `${metrics.llm_latency_ms_avg} ms` : "N/A"],
    ["Tokens sent", metrics?.prompt_tokens ?? 0],
    ["Tokens received", metrics?.completion_tokens ?? 0],
    [
      "Source checks",
      metrics ? `${metrics.grounding_passes} passed · ${metrics.grounding_failures} flagged` : "N/A",
    ],
    ["Last request ID", metrics?.last_request_id || "N/A"],
  ];

  return (
    <Dialog eyebrow="Details" title="Behind the answers" onClose={onClose}>
      <dl className="stats">
        {stats.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <h3 className="drawer-sub">Passages found for the last question</h3>
      {retrieval.length === 0 ? (
        <p className="empty-note">Ask a question to see which passages were found.</p>
      ) : (
        <ol className="hits">
          {retrieval.map((hit) => (
            <li key={hit.id}>
              <div className="hit-head">
                <strong>{shortTitle(hit.title)}</strong>
                <span>
                  {hit.doc_type === "resume" ? "Resume" : "Posting"} · {hit.section}
                </span>
              </div>
              <p>{hit.preview}</p>
              <span className="hit-score">
                Match {hit.score.toFixed(2)} · keyword {hit.bm25.toFixed(2)} · meaning{" "}
                {hit.vector.toFixed(2)}
              </span>
            </li>
          ))}
        </ol>
      )}
      <p className="fine-print">
        The same counters are available at <code>/metrics</code> and <code>/health</code>.
      </p>
    </Dialog>
  );
}
