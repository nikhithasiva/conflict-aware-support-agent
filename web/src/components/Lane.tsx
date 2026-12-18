import type { ArticleMeta, PipelineResult, Ticket } from "../types/WebBundle";
import { actionLabel, findArticle, matchesExpected } from "../lib/bundle";
import { Evidence } from "./Evidence";

interface LaneProps {
  heading: string;
  isAgent: boolean;
  ticket: Ticket;
  result: PipelineResult | undefined;
  articles: ArticleMeta[];
  onViewTrace: (traceId: string) => void;
}

function Citations({ ids, articles }: { ids: string[]; articles: ArticleMeta[] }) {
  if (ids.length === 0) return <p className="muted">No citations.</p>;
  return (
    <ul className="citations">
      {ids.map((id) => {
        const article = findArticle(articles, id);
        return (
          <li key={id}>
            {article ? `${article.title} (updated ${article.updated})` : id}
          </li>
        );
      })}
    </ul>
  );
}

export function Lane({ heading, isAgent, ticket, result, articles, onViewTrace }: LaneProps) {
  const headingId = `lane-${heading.replace(/\s+/g, "-").toLowerCase()}`;
  if (!result) {
    return (
      <section className="lane" aria-labelledby={headingId}>
        <h3 id={headingId}>{heading}</h3>
        <p className="empty">No result recorded for this ticket in this repeat.</p>
      </section>
    );
  }
  const matched = matchesExpected(result, ticket);
  const escalatedConflict = result.action === "escalate_conflict";
  return (
    <section
      className={`lane${isAgent ? " lane-agent" : ""}`}
      aria-labelledby={headingId}
    >
      <h3 id={headingId}>{heading}</h3>
      <p className={`action-label${escalatedConflict ? " action-conflict" : ""}`}>
        {actionLabel(result.action)}
      </p>
      <p className={`match ${matched ? "match-yes" : "match-no"}`}>
        Expected: {actionLabel(ticket.expected_action)}.{" "}
        {matched ? "Matched the expected action." : "Did not match the expected action."}
      </p>
      <h4>Reply to customer</h4>
      <p className="reply">{result.reply}</p>
      <h4>Citations</h4>
      <Citations ids={result.citations} articles={articles} />
      {result.internal_note !== null && (
        <>
          <h4>Internal note</h4>
          <p className="note">{result.internal_note}</p>
        </>
      )}
      {result.check?.conflict && (
        <Evidence check={result.check} flaggedPair={result.flagged_pair} articles={articles} />
      )}
      <button type="button" className="button" onClick={() => onViewTrace(result.trace_id)}>
        View trace
      </button>
    </section>
  );
}
