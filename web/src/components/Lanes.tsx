import type { ArticleMeta, BundleRun, Ticket } from "../types/WebBundle";
import { AGENT_PIPELINE, PLAIN_PIPELINE, findResult } from "../lib/bundle";
import { Evidence } from "./Evidence";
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
  const agentResult = findResult(runs, AGENT_PIPELINE, repeat, ticket.id);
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
          result={agentResult}
          articles={articles}
          onViewTrace={onViewTrace}
        />
      </div>
      {agentResult?.check && (
        <Evidence check={agentResult.check} flaggedPair={agentResult.flagged_pair} articles={articles} />
      )}
    </section>
  );
}
