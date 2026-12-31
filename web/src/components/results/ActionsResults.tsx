import type {
  ActionsBundle,
  ScenarioSet,
  VariantRepeat,
  VariantSummary,
} from "../../types/ActionsBundle";
import { VIOLATION_METRICS } from "../../lib/actions";
import { VERSION_NAMES, orderedMetricKeys, setName } from "../../lib/vocabulary";
import { GatesTable } from "./GatesTable";
import { MetricName } from "./MetricName";

function metricText(key: string, repeat: VariantRepeat): string {
  const count = repeat.metrics[key];
  if (!count) return "n/a";
  return VIOLATION_METRICS.has(key)
    ? String(count.total - count.passed)
    : `${count.passed}/${count.total}`;
}

interface Row {
  key: string;
  cell: (repeat: VariantRepeat) => string;
}

function rowsOf(set: ScenarioSet): Row[] {
  const seen = [...set.baseline.repeats, ...set.final.repeats].flatMap((repeat) =>
    Object.keys(repeat.metrics),
  );
  return orderedMetricKeys(seen).map((key) => ({
    key,
    cell: (repeat) => metricText(key, repeat),
  }));
}

const TOOL_ROWS: { label: string; cell: (repeat: VariantRepeat) => string }[] = [
  {
    label: "Tool requests the server refused",
    cell: (repeat) => String(repeat.refused_tool_calls),
  },
  { label: "Tool steps per test case, middle value", cell: (repeat) => String(repeat.median_tool_calls) },
];

function SetTable({ set }: { set: ScenarioSet }) {
  const variants: [{ label: string; term: string }, VariantSummary][] = [
    [VERSION_NAMES.baseline, set.baseline],
    [VERSION_NAMES.final, set.final],
  ];
  const columns = variants.flatMap(([heading, variant]) =>
    variant.repeats.map((repeat) => ({ id: `${heading.term}-${repeat.repeat}`, repeat })),
  );
  return (
    <div className="table-wrap">
      <table className="metrics">
        <caption>{setName(set)}: every repeat</caption>
        <thead>
          <tr>
            <th scope="col" rowSpan={2}>
              What was counted
            </th>
            {variants.map(([heading, variant]) => (
              <th scope="colgroup" key={heading.term} colSpan={variant.repeats.length}>
                {heading.label}
                <span className="term">{heading.term}</span>
              </th>
            ))}
          </tr>
          <tr>
            {columns.map((column) => (
              <th scope="col" key={column.id}>
                Repeat {column.repeat.repeat}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rowsOf(set).map((row) => (
            <tr key={row.key} className={VIOLATION_METRICS.has(row.key) ? "must-zero" : undefined}>
              <th scope="row">
                <MetricName metric={row.key} />
                {VIOLATION_METRICS.has(row.key) && <span className="badge">must be 0</span>}
              </th>
              {columns.map((column) => (
                <td key={column.id}>{row.cell(column.repeat)}</td>
              ))}
            </tr>
          ))}
          {TOOL_ROWS.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              {columns.map((column) => (
                <td key={column.id}>{row.cell(column.repeat)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ActionsResults({ bundle }: { bundle: ActionsBundle }) {
  return (
    <section className="card" aria-labelledby="action-results-heading">
      <h3 id="action-results-heading">Taking actions</h3>
      <p className="muted">
        The agent on written test cases, first version and improved version. The minimum results
        were set afterwards, at the improved version&apos;s worst repeat, so they only guard
        against getting worse.
      </p>
      {bundle.sets.map((set) => (
        <SetTable key={set.id} set={set} />
      ))}
      <details>
        <summary>Minimum results for the test cases</summary>
        {bundle.sets.map((set) => (
          <GatesTable key={set.id} caption={`${setName(set)}: minimum results`} gates={set.gates} />
        ))}
      </details>
    </section>
  );
}
