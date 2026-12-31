"use client";

import { useState } from "react";

import type { ActionsBundle, ScenarioSet } from "../../types/ActionsBundle";
import {
  CATEGORY_LABELS,
  defaultScenarioId,
  defaultSet,
  runFor,
  setRepeats,
} from "../../lib/actions";
import type { ScenarioFilter } from "../../lib/actions";
import { OutcomePanel } from "./OutcomePanel";
import { ScenarioList } from "./ScenarioList";
import { Timeline } from "./Timeline";

const NO_FILTER: ScenarioFilter = { category: "all", show: "all" };

function passedCount(set: ScenarioSet, variant: "baseline" | "final", repeat: number): string {
  const counted = set[variant].repeats.find((item) => item.repeat === repeat);
  const count = counted?.metrics.action_scenarios_passed;
  return count ? `${count.passed} of ${count.total}` : "n/a";
}

export function ActionsTab({ bundle }: { bundle: ActionsBundle }) {
  const initial = defaultSet(bundle);
  const [setId, setSetId] = useState(initial?.id);
  const [scenarioId, setScenarioId] = useState(defaultScenarioId(initial));
  const [repeat, setRepeat] = useState(1);
  const [filter, setFilter] = useState<ScenarioFilter>(NO_FILTER);

  const set = bundle.sets.find((candidate) => candidate.id === setId);
  if (!set) return <p className="empty">No action runs are recorded.</p>;
  const scenario = set.scenarios.find((candidate) => candidate.id === scenarioId);
  const run = scenario && runFor(scenario, repeat);

  function selectSet(next: ScenarioSet) {
    setSetId(next.id);
    setScenarioId(defaultScenarioId(next));
    setFilter(NO_FILTER);
  }

  return (
    <>
      <div className="toolbar">
        <div className="filters" role="group" aria-label="Scenario set">
          {bundle.sets.map((candidate) => (
            <button
              key={candidate.id}
              type="button"
              className="chip"
              aria-pressed={candidate.id === set.id}
              onClick={() => selectSet(candidate)}
            >
              {candidate.label}
            </button>
          ))}
        </div>
        <label>
          Repeat{" "}
          <select value={repeat} onChange={(event) => setRepeat(Number(event.target.value))}>
            {setRepeats(set).map((number) => (
              <option key={number} value={number}>
                Run {number}
              </option>
            ))}
          </select>
        </label>
        <p className="muted">
          Run {repeat} passed: final {passedCount(set, "final", repeat)}, baseline{" "}
          {passedCount(set, "baseline", repeat)}.
        </p>
      </div>
      <main className="columns action-columns">
        <ScenarioList
          scenarios={set.scenarios}
          repeat={repeat}
          filter={filter}
          selectedId={scenarioId}
          onFilterChange={setFilter}
          onSelect={setScenarioId}
        />
        {scenario && run ? (
          <>
            <section className="panel" aria-labelledby="conversation-heading">
              <h2 id="conversation-heading">
                {scenario.id}: {CATEGORY_LABELS[scenario.category]}
              </h2>
              <p className="muted small">
                Recorded run of the final agent. A request to refund or change an email does
                nothing until a person approves it.
              </p>
              <Timeline scenario={scenario} run={run} />
            </section>
            <OutcomePanel scenario={scenario} run={run} />
          </>
        ) : (
          <p className="empty">Select a scenario.</p>
        )}
      </main>
    </>
  );
}
