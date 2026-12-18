import type { ArticleMeta, BundleRun, Ticket } from "../types/WebBundle";
import { AGENT_PIPELINE, PLAIN_PIPELINE, findResult } from "../lib/bundle";
import { Lane } from "./Lane";

interface LanesProps {
  ticket: Ticket | undefined;
  runs: BundleRun[];
  repeat: number;
  articles: ArticleMeta[];
  onViewTrace: (traceId: string) => void;
}

export function Lanes({ ticket, runs, repeat, articles, onViewTrace }: LanesProps) {
  if (!ticket) {
    return (
      <section className="panel">
        <p className="empty">Select a ticket to compare the two pipelines.</p>
      </section>
    );
  }
  return (
    <section className="panel" aria-label={`Ticket ${ticket.id}`}>
      <h2>Ticket {ticket.id}</h2>
      <p className="ticket-text">{ticket.text}</p>
      <div className="lanes">
        <Lane
          heading="Plain bot"
          isAgent={false}
          ticket={ticket}
          result={findResult(runs, PLAIN_PIPELINE, repeat, ticket.id)}
          articles={articles}
          onViewTrace={onViewTrace}
        />
        <Lane
          heading="Conflict-aware agent"
          isAgent
          ticket={ticket}
          result={findResult(runs, AGENT_PIPELINE, repeat, ticket.id)}
          articles={articles}
          onViewTrace={onViewTrace}
        />
      </div>
    </section>
  );
}
