import { useState } from "react";

import type { ActionsBundle, ScenarioSet } from "../../types/ActionsBundle";
import { firstFailedRepeat, runFor, setRepeats } from "../../lib/actions";
import type { ScenarioFilter } from "../../lib/actions";
import {
  defaultActionId,
  defaultScenarioId,
  failedExample,
  findScenario,
  successExample,
} from "../../lib/examples";
import { RunPicker } from "../RunPicker";
import { TabIntro } from "../TabIntro";
import { OutcomePanel } from "./OutcomePanel";
import { RoundPicker } from "./RoundPicker";
import { ScenarioList } from "./ScenarioList";
import { ScenarioView } from "./ScenarioView";

const NO_FILTER: ScenarioFilter = { category: "all", show: "all" };

interface ActionsTabProps {
  bundle: ActionsBundle;
  scenarioId: string | undefined;
  onSelect: (scenarioId: string) => void;
}

function passedText(set: ScenarioSet, repeat: number): string {
  const count = set.final.repeats.find((item) => item.repeat === repeat)?.metrics
    .action_scenarios_passed;
  return count ? `${count.passed} of ${count.total} scenarios passed` : "no count recorded";
}

interface ShortcutsProps {
  bundle: ActionsBundle;
  onSelect: (scenarioId: string) => void;
}

function Shortcuts({ bundle, onSelect }: ShortcutsProps) {
  const success = successExample(bundle);
  const failure = failedExample(bundle);
  return (
    <div className="shortcuts">
      {success && (
        <button type="button" className="button" onClick={() => onSelect(success)}>
          Show a success
        </button>
      )}
      {failure && (
        <button type="button" className="button button-strong" onClick={() => onSelect(failure)}>
          Show one it got wrong
        </button>
      )}
    </div>
  );
}

export function ActionsTab({ bundle, scenarioId, onSelect }: ActionsTabProps) {
  const [filter, setFilter] = useState<ScenarioFilter>(NO_FILTER);
  const [chosen, setChosen] = useState<{ scenarioId: string; repeat: number }>();
  const found =
    findScenario(bundle, scenarioId) ?? findScenario(bundle, defaultActionId(bundle));
  if (!found) return <p className="empty">No action runs are recorded.</p>;
  const { set, scenario } = found;
  const repeats = setRepeats(set);
  const repeat =
    chosen?.scenarioId === scenario.id
      ? chosen.repeat
      : (firstFailedRepeat(scenario) ?? repeats[0] ?? 1);
  const run = runFor(scenario, repeat);

  function select(next: string) {
    setFilter(NO_FILTER);
    setChosen(undefined);
    onSelect(next);
  }

  function selectRound(next: ScenarioSet) {
    const first = defaultScenarioId(next);
    if (first) select(first);
  }

  return (
    <>
      <TabIntro title="Taking actions">
        Here the agent works on a customer&apos;s account. It can look things up and reply, but a
        refund or billing email change is only a request until a person approves it. Pick a
        scripted scenario to read what happened.
      </TabIntro>
      <Shortcuts bundle={bundle} onSelect={select} />
      <div className="controls">
        <RoundPicker bundle={bundle} current={set} onChange={selectRound} />
        <RunPicker
          repeats={repeats}
          repeat={repeat}
          subject="scenario"
          onChange={(next) => setChosen({ scenarioId: scenario.id, repeat: next })}
        />
      </div>
      <p className="muted small">
        Round 2 was written after round 1 proved too easy. {set.label}, run {repeat}:{" "}
        {passedText(set, repeat)}.
      </p>
      <div className="browser">
        <ScenarioList
          scenarios={set.scenarios}
          repeat={repeat}
          filter={filter}
          selectedId={scenario.id}
          onFilterChange={setFilter}
          onSelect={onSelect}
        />
        {run ? (
          <div className="stack">
            <ScenarioView scenario={scenario} run={run} />
            <OutcomePanel scenario={scenario} run={run} />
          </div>
        ) : (
          <p className="empty">This run was not recorded.</p>
        )}
      </div>
    </>
  );
}
