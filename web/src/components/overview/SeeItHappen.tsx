import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import { firstLine } from "../../lib/actions";
import {
  contradictionExample,
  findScenario,
  failedExample,
  lookalikeExample,
  refundWaitingExample,
} from "../../lib/examples";
import type { Route } from "../../lib/route";
import { firstWords } from "../../lib/vocabulary";

interface Entry {
  title: string;
  quote: string;
  route: Route;
}

function ticketEntry(bundle: WebBundle, id: string | undefined, title: string): Entry[] {
  const ticket = bundle.tickets.find((candidate) => candidate.id === id);
  if (!ticket) return [];
  return [{ title, quote: ticket.text, route: { tab: "answers", item: ticket.id } }];
}

function scenarioEntry(actions: ActionsBundle, id: string | undefined, title: string): Entry[] {
  const found = findScenario(actions, id);
  if (!found) return [];
  return [{ title, quote: firstLine(found.scenario), route: { tab: "actions", item: id } }];
}

export function exampleEntries(bundle: WebBundle, actions?: ActionsBundle): Entry[] {
  const questions = [
    ...ticketEntry(bundle, contradictionExample(bundle), "Catch a contradiction"),
    ...ticketEntry(bundle, lookalikeExample(bundle), "Not fooled by a look-alike"),
  ];
  if (!actions) return questions;
  return [
    ...questions,
    ...scenarioEntry(actions, refundWaitingExample(actions), "A refund waits for approval"),
    ...scenarioEntry(actions, failedExample(actions), "One it got wrong"),
  ];
}

interface SeeItHappenProps {
  bundle: WebBundle;
  actions: ActionsBundle | undefined;
  onOpen: (route: Route) => void;
}

export function SeeItHappen({ bundle, actions, onOpen }: SeeItHappenProps) {
  const entries = exampleEntries(bundle, actions);
  if (entries.length === 0) return null;
  return (
    <section aria-labelledby="see-heading">
      <h2 id="see-heading">See it happen</h2>
      <p className="muted">Real recorded examples. Pick one.</p>
      <ul className="examples">
        {entries.map((entry) => (
          <li key={entry.title}>
            <button type="button" className="card example" onClick={() => onOpen(entry.route)}>
              <span className="example-title">{entry.title}</span>
              <span className="example-quote">“{firstWords(entry.quote, 90)}”</span>
              <span className="example-go" aria-hidden="true">
                Open →
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
