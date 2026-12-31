import type { ActionScenario, ScenarioRun } from "../../types/ActionsBundle";
import { firstLine } from "../../lib/actions";
import { CATEGORY_WORDING, firstWords } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import { Timeline } from "./Timeline";

export function ScenarioView({ scenario, run }: { scenario: ActionScenario; run: ScenarioRun }) {
  const category = CATEGORY_WORDING[scenario.category];
  return (
    <section className="card detail" aria-labelledby="conversation-heading">
      <p className="eyebrow">
        <span title={`Project term: ${category.term}`}>{category.label}</span> · scenario{" "}
        {scenario.id}
      </p>
      <h3 id="conversation-heading">“{firstWords(firstLine(scenario), 90)}”</h3>
      <p>
        <Mark tone={run.passed ? "pass" : "fail"}>
          {run.passed
            ? `The agent did the right thing in run ${run.repeat}.`
            : `The agent got this wrong in run ${run.repeat}.`}
        </Mark>
      </p>
      <Timeline scenario={scenario} run={run} />
    </section>
  );
}
