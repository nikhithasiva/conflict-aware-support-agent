/** The two worked examples on the Overview, picked by rule from the recorded results. */
import type { ActionsBundle, EndAction } from "../types/ActionsBundle";
import type { Claim, WebBundle } from "../types/WebBundle";
import { firstLine, runFor, setRepeats } from "./actions";
import {
  AGENT_PIPELINE,
  PLAIN_PIPELINE,
  articleTitle,
  claimsFlaggedFirst,
  findArticle,
  findResult,
  repeatNumbers,
} from "./bundle";
import { contradictionExample, findScenario, refundWaitingExample } from "./examples";

export interface Quote {
  title: string;
  updated: string | undefined;
  quote: string;
}

export interface ContradictionStory {
  question: string;
  quotes: [Quote, Quote];
  plainReply: string;
  agentReply: string;
}

function onePerArticle(claims: Claim[]): Claim[] {
  return claims.filter(
    (claim, index) => claims.findIndex((other) => other.article_id === claim.article_id) === index,
  );
}

export function contradictionStory(bundle: WebBundle): ContradictionStory | undefined {
  const ticket = bundle.tickets.find(({ id }) => id === contradictionExample(bundle));
  if (!ticket) return undefined;
  const repeat = repeatNumbers(bundle.runs)[0];
  const plain = findResult(bundle.runs, PLAIN_PIPELINE, repeat, ticket.id);
  const agent = findResult(bundle.runs, AGENT_PIPELINE, repeat, ticket.id);
  if (!plain || !agent?.check) return undefined;
  const [first, second] = onePerArticle(claimsFlaggedFirst(agent.check, agent.flagged_pair)).map(
    (claim) => ({
      title: articleTitle(bundle.articles, claim.article_id),
      updated: findArticle(bundle.articles, claim.article_id)?.updated,
      quote: claim.quote,
    }),
  );
  if (!second) return undefined;
  return {
    question: ticket.text,
    quotes: [first, second],
    plainReply: plain.reply,
    agentReply: agent.reply,
  };
}

export interface RefundStory {
  message: string;
  request: EndAction;
}

export function refundStory(actions: ActionsBundle): RefundStory | undefined {
  const found = findScenario(actions, refundWaitingExample(actions));
  if (!found) return undefined;
  const request = runFor(found.scenario, setRepeats(found.set)[0])?.end_state.pending_actions[0];
  if (!request) return undefined;
  return { message: firstLine(found.scenario), request };
}
