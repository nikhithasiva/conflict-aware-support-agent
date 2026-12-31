import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import type { Route } from "../../lib/route";
import { actionResult, answerResult, regression } from "../../lib/sentences";
import type { ResultPair } from "../../lib/sentences";

interface SummaryProps {
  bundle: WebBundle;
  actions: ActionsBundle | undefined;
  onOpen: (route: Route) => void;
}

function PairLine({ title, pair }: { title: string; pair: ResultPair | undefined }) {
  if (!pair) return null;
  return (
    <li>
      <strong>{title}:</strong> {pair.result.text} {pair.safety.text}.
    </li>
  );
}

export function Summary({ bundle, actions, onOpen }: SummaryProps) {
  const worse = actions && regression(actions);
  return (
    <section className="card" aria-labelledby="summary-heading">
      <h3 id="summary-heading">In short</h3>
      <ul className="summary-lines">
        <PairLine title="Answering questions" pair={answerResult(bundle)} />
        <PairLine title="Taking actions" pair={actions && actionResult(actions)} />
        {worse && (
          <li>
            {worse.text}{" "}
            {worse.scenarioIds.map((id) => (
              <button
                key={id}
                type="button"
                className="link-button"
                onClick={() => onOpen({ tab: "actions", item: id })}
              >
                See {id}
              </button>
            ))}
          </li>
        )}
      </ul>
    </section>
  );
}
