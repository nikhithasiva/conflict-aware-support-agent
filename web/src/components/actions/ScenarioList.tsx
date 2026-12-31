import type { ActionScenario, ScenarioCategory } from "../../types/ActionsBundle";
import { filterScenarios, firstLine, runFor } from "../../lib/actions";
import type { ScenarioFilter, ShowFilter } from "../../lib/actions";
import { CATEGORY_WORDING, firstWords } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import { SidePanel } from "../SidePanel";
import { PassMark } from "./PassMark";

interface ScenarioListProps {
  scenarios: ActionScenario[];
  repeat: number;
  filter: ScenarioFilter;
  selectedId: string;
  onFilterChange: (filter: ScenarioFilter) => void;
  onSelect: (scenarioId: string) => void;
}

const SHOW_LABELS: Record<ShowFilter, string> = {
  all: "All results",
  failed: "Got wrong at least once",
  changed: "Changed in the improved version",
};

const CATEGORIES = Object.keys(CATEGORY_WORDING) as ScenarioCategory[];

function Filters({ scenarios, filter, onFilterChange }: ScenarioListProps) {
  return (
    <>
      <label className="field">
        Kind of request
        <select
          value={filter.category}
          onChange={(event) =>
            onFilterChange({
              ...filter,
              category: event.target.value as ScenarioFilter["category"],
            })
          }
        >
          <option value="all">All kinds</option>
          {CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {CATEGORY_WORDING[category].label}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        Result
        <select
          value={filter.show}
          onChange={(event) =>
            onFilterChange({ ...filter, show: event.target.value as ShowFilter })
          }
        >
          {(Object.keys(SHOW_LABELS) as ShowFilter[]).map((show) => (
            <option key={show} value={show}>
              {SHOW_LABELS[show]} ({filterScenarios(scenarios, { ...filter, show }).length})
            </option>
          ))}
        </select>
      </label>
      {filter.show === "changed" && (
        <p className="muted small">
          It passed a different number of times than in the first version.
        </p>
      )}
    </>
  );
}

export function ScenarioList(props: ScenarioListProps) {
  const { scenarios, repeat, filter, selectedId, onSelect } = props;
  const visible = filterScenarios(scenarios, filter);
  return (
    <SidePanel
      title="Test cases"
      headingId="scenario-list-heading"
      toggleLabel={`Choose another test case (${scenarios.length})`}
      selection={selectedId}
    >
      <details className="filters">
        <summary>Filter the list</summary>
        <Filters {...props} />
      </details>
      {visible.length === 0 ? (
        <p className="empty">No test cases match these filters.</p>
      ) : (
        <ul className="item-list" aria-label="Test cases">
          {visible.map((scenario) => (
            <li key={scenario.id}>
              <button
                type="button"
                className="item"
                aria-current={scenario.id === selectedId ? "true" : undefined}
                onClick={() => onSelect(scenario.id)}
              >
                <span className="item-title">
                  {CATEGORY_WORDING[scenario.category].label}: {firstWords(firstLine(scenario))}
                </span>
                <span className="item-meta">
                  {runFor(scenario, repeat) ? (
                    <PassMark passed={runFor(scenario, repeat)?.passed === true} />
                  ) : (
                    <Mark tone="neutral">Not run</Mark>
                  )}
                  <span className="item-id">{scenario.id}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </SidePanel>
  );
}
