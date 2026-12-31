import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import { ACTION_CAVEATS, ANSWER_CAVEATS } from "../../lib/caveats";
import { TabIntro } from "../TabIntro";
import { ActionsResults } from "./ActionsResults";
import { AnswerResults } from "./AnswerResults";
import { TechnicalDetails } from "./TechnicalDetails";

function Caveats({ title, items }: { title: string; items: string[] }) {
  return (
    <>
      <h4>{title}</h4>
      <ul className="caveats">
        {items.map((caveat) => (
          <li key={caveat}>{caveat}</li>
        ))}
      </ul>
    </>
  );
}

export function ResultsTab({ bundle, actions }: { bundle: WebBundle; actions?: ActionsBundle }) {
  return (
    <>
      <TabIntro title="All results">
        Every count behind the Overview. Each cell is passed/total. Rows about mistakes (wrong
        hand-offs, changes without approval, data revealed) instead count how many went wrong.
        Every test set was run several times; each run is shown, nothing is averaged.
      </TabIntro>
      <p className="scroll-hint muted small">Swipe a table sideways to see every run.</p>
      <AnswerResults bundle={bundle} />
      {actions && <ActionsResults bundle={actions} />}
      <section className="card" aria-labelledby="limits-heading">
        <h3 id="limits-heading">What limits these results</h3>
        <Caveats title="Answering questions" items={ANSWER_CAVEATS} />
        {actions && <Caveats title="Taking actions" items={ACTION_CAVEATS} />}
      </section>
      <TechnicalDetails report={bundle.report} actions={actions} />
    </>
  );
}
