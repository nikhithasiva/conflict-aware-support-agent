import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import {
  ACTION_CAVEATS,
  ANSWER_CAVEATS,
  PLAIN_ACTION_LIMITS,
  PLAIN_ANSWER_LIMITS,
} from "../../lib/caveats";
import type { Route } from "../../lib/route";
import { TabIntro } from "../TabIntro";
import { ActionsResults } from "./ActionsResults";
import { AnswerResults } from "./AnswerResults";
import { Summary } from "./Summary";
import { TechnicalDetails } from "./TechnicalDetails";

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <>
      <h4>{title}</h4>
      <ul className="caveats">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </>
  );
}

function Limits({ withActions }: { withActions: boolean }) {
  return (
    <section className="card" aria-labelledby="limits-heading">
      <h3 id="limits-heading">What limits these results</h3>
      <List title="Answering questions" items={PLAIN_ANSWER_LIMITS} />
      {withActions && <List title="Taking actions" items={PLAIN_ACTION_LIMITS} />}
      <details>
        <summary>Exact wording from the project README</summary>
        <List title="Answering questions" items={ANSWER_CAVEATS} />
        {withActions && <List title="Taking actions" items={ACTION_CAVEATS} />}
      </details>
    </section>
  );
}

interface ResultsTabProps {
  bundle: WebBundle;
  actions?: ActionsBundle;
  onOpen: (route: Route) => void;
}

export function ResultsTab({ bundle, actions, onOpen }: ResultsTabProps) {
  return (
    <>
      <TabIntro title="All results">
        In the tables, each cell is passed/total. Rows about mistakes count how many went wrong.
        Every repeat of each test is shown; nothing is averaged.
      </TabIntro>
      <Summary bundle={bundle} actions={actions} onOpen={onOpen} />
      <p className="scroll-hint muted small">Swipe a table sideways to see every repeat.</p>
      <AnswerResults bundle={bundle} />
      {actions && <ActionsResults bundle={actions} />}
      <Limits withActions={actions !== undefined} />
      <TechnicalDetails report={bundle.report} actions={actions} />
    </>
  );
}
