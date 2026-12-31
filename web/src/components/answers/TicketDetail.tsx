import type { ArticleMeta, BundleRun, PipelineResult, Ticket } from "../../types/WebBundle";
import { AGENT_PIPELINE, PLAIN_PIPELINE, findResult, repeatNumbers } from "../../lib/bundle";
import { verdictFor } from "../../lib/verdict";
import { GROUP_WORDING, ticketCategoryLabel } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import { RepeatSwitch } from "../RepeatSwitch";
import { Evidence } from "./Evidence";
import { Lane } from "./Lane";

interface TicketDetailProps {
  ticket: Ticket | undefined;
  runs: BundleRun[];
  repeat: number;
  onRepeatChange: (repeat: number) => void;
  articles: ArticleMeta[];
  onViewTrace: (traceId: string) => void;
}

function VerdictLine(props: { who: string; result: PipelineResult | undefined; ticket: Ticket }) {
  const { who, result, ticket } = props;
  if (!result) return null;
  const verdict = verdictFor(who, result, ticket);
  return (
    <li className={`verdict verdict-${verdict.right ? "pass" : "fail"}`}>
      <Mark tone={verdict.right ? "pass" : "fail"}>{verdict.text}</Mark>
    </li>
  );
}

function Question({ ticket }: { ticket: Ticket }) {
  const group = GROUP_WORDING[ticket.group];
  return (
    <>
      <h3>The customer asked</h3>
      <blockquote className="bubble bubble-customer">{ticket.text}</blockquote>
      <p>
        <strong title={`Project term: ${group.term}`}>{group.label}.</strong> {group.help}
      </p>
    </>
  );
}

export function TicketDetail(props: TicketDetailProps) {
  const { ticket, runs, repeat, articles, onViewTrace } = props;
  if (!ticket) {
    return (
      <section className="card">
        <p className="empty">Select a ticket to compare the two.</p>
      </section>
    );
  }
  const plain = findResult(runs, PLAIN_PIPELINE, repeat, ticket.id);
  const agent = findResult(runs, AGENT_PIPELINE, repeat, ticket.id);
  return (
    <section className="card detail" aria-label={`Ticket ${ticket.id}`}>
      <div className="detail-top">
        <p className="eyebrow">
          {ticketCategoryLabel(ticket.category)} · ticket {ticket.id}
        </p>
        <RepeatSwitch
          repeats={repeatNumbers(runs)}
          repeat={repeat}
          onChange={props.onRepeatChange}
        />
      </div>
      <ul className="verdicts" aria-label="What each bot did">
        <VerdictLine who="The agent" result={agent} ticket={ticket} />
        <VerdictLine who="The ordinary bot" result={plain} ticket={ticket} />
      </ul>
      <Question ticket={ticket} />
      {agent?.check && (
        <Evidence check={agent.check} flaggedPair={agent.flagged_pair} articles={articles} />
      )}
      <div className="lanes">
        <Lane
          heading="Ordinary bot"
          summary="Answers from whatever the search finds."
          result={plain}
          articles={articles}
          onViewTrace={onViewTrace}
        />
        <Lane
          heading="This agent"
          summary="Checks the articles against each other first."
          result={agent}
          articles={articles}
          onViewTrace={onViewTrace}
        />
      </div>
    </section>
  );
}
