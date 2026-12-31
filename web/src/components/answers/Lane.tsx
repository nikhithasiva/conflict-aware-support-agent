import type { ArticleMeta, PipelineResult } from "../../types/WebBundle";
import { findArticle } from "../../lib/bundle";
import { OUTCOME_LABELS } from "../../lib/vocabulary";

interface LaneProps {
  heading: string;
  summary: string;
  result: PipelineResult | undefined;
  articles: ArticleMeta[];
  onViewTrace: (traceId: string) => void;
}

function Citations({ ids, articles }: { ids: string[]; articles: ArticleMeta[] }) {
  if (ids.length === 0) return null;
  return (
    <div className="citations">
      <p className="muted small">Based on:</p>
      <ul>
        {ids.map((id) => {
          const article = findArticle(articles, id);
          return (
            <li key={id}>{article ? `${article.title} (updated ${article.updated})` : id}</li>
          );
        })}
      </ul>
    </div>
  );
}

export function Lane({ heading, summary, result, articles, onViewTrace }: LaneProps) {
  const headingId = `lane-${heading.replace(/\s+/g, "-").toLowerCase()}`;
  return (
    <section className="lane" aria-labelledby={headingId}>
      <h4 id={headingId}>{heading}</h4>
      <p className="muted small">{summary}</p>
      {!result ? (
        <p className="empty">No result recorded for this ticket in this run.</p>
      ) : (
        <>
          <p className={`chip chip-${result.action === "answer" ? "neutral" : "wait"}`}>
            {OUTCOME_LABELS[result.action]}
          </p>
          <p className="muted small">Reply sent to the customer:</p>
          <p className="bubble bubble-agent">{result.reply}</p>
          <Citations ids={result.citations} articles={articles} />
          <details>
            <summary>Show details</summary>
            {result.internal_note !== null && (
              <>
                <p className="muted small">Note left for the support team:</p>
                <p className="note">{result.internal_note}</p>
              </>
            )}
            <button type="button" className="button" onClick={() => onViewTrace(result.trace_id)}>
              View the steps (trace)
            </button>
          </details>
        </>
      )}
    </section>
  );
}
