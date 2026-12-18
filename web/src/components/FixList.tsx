import type { ArticleMeta, FixListEntry } from "../types/WebBundle";
import { articleTitle, sortFixList } from "../lib/bundle";

interface FixListProps {
  entries: FixListEntry[];
  articles: ArticleMeta[];
  onSelectTicket: (ticketId: string) => void;
}

export function FixList({ entries, articles, onSelectTicket }: FixListProps) {
  const ranked = sortFixList(entries);
  return (
    <section className="panel" aria-labelledby="fix-list-heading">
      <h2 id="fix-list-heading">Fix list</h2>
      {ranked.length === 0 ? (
        <p className="empty">No conflicting article pairs were flagged.</p>
      ) : (
        <ol className="fix-list">
          {ranked.map((entry) => (
            <li key={`${entry.pair.article_a}|${entry.pair.article_b}`} className="fix-item">
              <p className="fix-pair">
                {articleTitle(articles, entry.pair.article_a)} vs{" "}
                {articleTitle(articles, entry.pair.article_b)}
              </p>
              <p>Hits: {entry.hits}</p>
              {entry.likely_stale && (
                <p className="suggestion">
                  Likely stale: {articleTitle(articles, entry.likely_stale)}
                </p>
              )}
              {!entry.is_planted_pair && (
                <p className="warning">Not a planted contradiction</p>
              )}
              <p>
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
          ))}
        </ol>
      )}
    </section>
  );
}
