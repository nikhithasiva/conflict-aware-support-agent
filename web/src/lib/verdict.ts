import type { Action, PipelineResult, Ticket } from "../types/WebBundle";
import { matchesExpected } from "./bundle";

const DID: Record<Action, string> = {
  answer: "answered the customer",
  escalate_conflict: "handed it to a person, with both quotes",
  escalate_no_coverage: "handed it to a person, saying no article covers it",
  escalate_check_failed: "handed it to a person because it could not confirm its own check",
};

const RIGHT_MOVE: Record<Action, string> = {
  answer: "answer it",
  escalate_conflict: "hand it to a person, because the help articles disagree",
  escalate_no_coverage: "hand it to a person, because no article covers it",
  escalate_check_failed: "hand it to a person",
};

export interface Verdict {
  right: boolean;
  text: string;
}

export function verdictFor(who: string, result: PipelineResult, ticket: Ticket): Verdict {
  const right = matchesExpected(result, ticket);
  const judgement = right
    ? "That was the right move."
    : `The right move was to ${RIGHT_MOVE[ticket.expected_action]}.`;
  return { right, text: `${who} ${DID[result.action]}. ${judgement}` };
}
