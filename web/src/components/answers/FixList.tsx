import type { ArticleMeta, FixListEntry } from "../../types/WebBundle";
import { articleTitle, sortFixList } from "../../lib/bundle";

interface FixListProps {
  entries: FixListEntry[];
  articles: ArticleMeta[];
  onSelectTicket: (ticketId: string) => void;
}

interface FixItemProps extends Omit<FixListProps, "entries"> {
  entry: FixListEntry;
}

function FixItem({ entry, articles, onSelectTicket }: FixItemProps) {
  return (
    <li className="fix-item">
      <p className="fix-pair">
        {articleTitle(articles, entry.pair.article_a)} vs{" "}
        {articleTitle(articles, entry.pair.article_b)}
      </p>
      <p className="small">
        Flagged {entry.hits} {entry.hits === 1 ? "time" : "times"} across all repeats of the test
      </p>
      {entry.likely_stale && (
        <p className="small">Likely out of date: {articleTitle(articles, entry.likely_stale)}</p>
      )}
      {!entry.is_planted_pair && (
        <p className="small warning">
          <span aria-hidden="true">✕ </span>Not a planted contradiction
        </p>
      )}
      <p className="small">
        Tickets:{" "}
        {entry.ticket_ids.map((ticketId) => (
          <button
            key={ticketId}
            type="button"
            className="link-button"
            onClick={() => onSelectTicket(ticketId)}
          >
            {ticketId}
          </button>
        ))}
      </p>
    </li>
  );
}

export function FixList({ entries, articles, onSelectTicket }: FixListProps) {
  const ranked = sortFixList(entries);
  return (
    <details className="card fix-list-card">
      <summary>Help articles to fix ({ranked.length} pairs)</summary>
      <p className="muted">
        Pairs of help articles the agent found contradicting each other, most-hit first — a to-do
        list for whoever maintains the help centre.
      </p>
      {ranked.length === 0 ? (
        <p className="empty">No conflicting article pairs were flagged.</p>
      ) : (
        <ol className="fix-list">
          {ranked.map((entry) => (
            <FixItem
              key={`${entry.pair.article_a}|${entry.pair.article_b}`}
              entry={entry}
              articles={articles}
              onSelectTicket={onSelectTicket}
            />
          ))}
        </ol>
      )}
    </details>
  );
}
