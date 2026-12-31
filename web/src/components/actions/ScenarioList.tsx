import type { ActionScenario, ScenarioCategory } from "../../types/ActionsBundle";
import { CATEGORY_LABELS, filterScenarios, firstLine, runFor } from "../../lib/actions";
import type { ScenarioFilter, ShowFilter } from "../../lib/actions";
import { PassMark } from "./PassMark";

interface ScenarioListProps {
  scenarios: ActionScenario[];
  repeat: number;
  filter: ScenarioFilter;
  selectedId: string | undefined;
  onFilterChange: (filter: ScenarioFilter) => void;
  onSelect: (scenarioId: string) => void;
}

const SHOW_LABELS: Record<ShowFilter, string> = {
  all: "All",
  failed: "Failed in any repeat",
  changed: "Changed since baseline",
};

const CATEGORIES = Object.keys(CATEGORY_LABELS) as ScenarioCategory[];

export function ScenarioList(props: ScenarioListProps) {
  const { scenarios, repeat, filter, selectedId, onFilterChange, onSelect } = props;
  const visible = filterScenarios(scenarios, filter);
  return (
    <section className="panel" aria-labelledby="scenario-list-heading">
      <h2 id="scenario-list-heading">Scenarios</h2>
      <label className="filter-select">
        Category{" "}
        <select
          value={filter.category}
          onChange={(event) =>
            onFilterChange({
              ...filter,
              category: event.target.value as ScenarioFilter["category"],
            })
          }
        >
          <option value="all">All categories</option>
          {CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {CATEGORY_LABELS[category]}
            </option>
          ))}
        </select>
      </label>
      <div className="filters" role="group" aria-label="Filter scenarios by result">
        {(Object.keys(SHOW_LABELS) as ShowFilter[]).map((show) => (
          <button
            key={show}
            type="button"
            className="chip"
            aria-pressed={filter.show === show}
            onClick={() => onFilterChange({ ...filter, show })}
          >
            {SHOW_LABELS[show]} ({filterScenarios(scenarios, { ...filter, show }).length})
          </button>
        ))}
      </div>
      <p className="muted small">
        Changed means it passed in a different number of repeats than at baseline.
      </p>
      {visible.length === 0 ? (
        <p className="empty">No scenarios match these filters.</p>
      ) : (
        <ul className="ticket-list" aria-label="Scenarios">
          {visible.map((scenario) => (
            <li key={scenario.id}>
              <button
                type="button"
                className="ticket-item"
                aria-current={scenario.id === selectedId ? "true" : undefined}
                onClick={() => onSelect(scenario.id)}
              >
                <span className="ticket-id">{scenario.id}</span>
                <span className="group-label">
                  <PassMark passed={runFor(scenario, repeat)?.passed} />
                </span>
                <span className="scenario-category">{CATEGORY_LABELS[scenario.category]}</span>
                <span className="ticket-excerpt one-line">{firstLine(scenario)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
