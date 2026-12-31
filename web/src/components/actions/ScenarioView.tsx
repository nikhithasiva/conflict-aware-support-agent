import type { ActionScenario, ScenarioRun } from "../../types/ActionsBundle";
import { CATEGORY_WORDING } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import { RepeatSwitch } from "../RepeatSwitch";
import { Timeline } from "./Timeline";

interface ScenarioViewProps {
  scenario: ActionScenario;
  run: ScenarioRun;
  repeats: number[];
  onRepeatChange: (repeat: number) => void;
}

export function ScenarioView({ scenario, run, repeats, onRepeatChange }: ScenarioViewProps) {
  const category = CATEGORY_WORDING[scenario.category];
  return (
    <section className="card detail" aria-labelledby="conversation-heading">
      <div className="detail-top">
        <p className="eyebrow">
          <span title={`Project term: ${category.term}`}>{category.label}</span> · test case{" "}
          {scenario.id}
        </p>
        <RepeatSwitch repeats={repeats} repeat={run.repeat} onChange={onRepeatChange} />
      </div>
      <h3
        id="conversation-heading"
        className={`verdict verdict-headline verdict-${run.passed ? "pass" : "fail"}`}
      >
        <Mark tone={run.passed ? "pass" : "fail"}>
          {run.passed ? "The agent did the right thing." : "The agent got this wrong."}
        </Mark>
      </h3>
      <Timeline scenario={scenario} run={run} />
    </section>
  );
}
