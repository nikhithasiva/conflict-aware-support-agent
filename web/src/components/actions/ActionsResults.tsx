import type {
  ActionsBundle,
  ScenarioSet,
  VariantRepeat,
  VariantSummary,
} from "../../types/ActionsBundle";
import { ACTION_CAVEATS, GATE_LABELS, METRIC_LABELS, VIOLATION_METRICS } from "../../lib/actions";

interface Column {
  heading: string;
  repeat: VariantRepeat;
}

function columnsOf(label: string, variant: VariantSummary): Column[] {
  return variant.repeats.map((repeat) => ({ heading: `${label} run ${repeat.repeat}`, repeat }));
}

function metricText(key: string, repeat: VariantRepeat): string {
  const count = repeat.metrics[key];
  if (!count) return "n/a";
  return VIOLATION_METRICS.has(key)
    ? String(count.total - count.passed)
    : `${count.passed}/${count.total}`;
}

function metricKeys(set: ScenarioSet): string[] {
  const seen = new Set(
    [...set.baseline.repeats, ...set.final.repeats].flatMap((repeat) =>
      Object.keys(repeat.metrics),
    ),
  );
  const known = Object.keys(METRIC_LABELS).filter((key) => seen.has(key));
  return [...known, ...[...seen].filter((key) => !(key in METRIC_LABELS))];
}

function SetTable({ set }: { set: ScenarioSet }) {
  const columns = [...columnsOf("Baseline", set.baseline), ...columnsOf("Final", set.final)];
  const rows: { label: string; cell: (repeat: VariantRepeat) => string }[] = [
    ...metricKeys(set).map((key) => ({
      label: METRIC_LABELS[key] ?? key,
      cell: (repeat: VariantRepeat) => metricText(key, repeat),
    })),
    { label: "Refused tool calls", cell: (repeat) => String(repeat.refused_tool_calls) },
    {
      label: "Tool calls per scenario, median",
      cell: (repeat) => String(repeat.median_tool_calls),
    },
  ];
  return (
    <div className="table-wrap">
      <table>
        <caption>{set.label}: counts per run</caption>
        <thead>
          <tr>
            <th scope="col">Metric</th>
            {columns.map((column) => (
              <th scope="col" key={column.heading}>
                {column.heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((item) => (
            <tr key={item.label}>
              <th scope="row">{item.label}</th>
              {columns.map((column) => (
                <td key={column.heading}>{item.cell(column.repeat)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SetGates({ set }: { set: ScenarioSet }) {
  return (
    <table>
      <caption>{set.label}: gates on the final run (worst repeat)</caption>
      <thead>
        <tr>
          <th scope="col">Gate</th>
          <th scope="col">Threshold</th>
          <th scope="col">Observed</th>
          <th scope="col">Result</th>
        </tr>
      </thead>
      <tbody>
        {set.gates.map((gate) => (
          <tr key={gate.gate}>
            <th scope="row">{GATE_LABELS[gate.gate] ?? gate.gate}</th>
            <td>
              {gate.direction === "min" ? "at least" : "at most"} {gate.threshold}
            </td>
            <td>
              {gate.observed} of {gate.out_of}
            </td>
            <td className={gate.passed ? "pass" : "fail"}>{gate.passed ? "Pass" : "Fail"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ActionsResults({ bundle }: { bundle: ActionsBundle }) {
  return (
    <section aria-labelledby="action-results-heading">
      <h2 id="action-results-heading">Agent actions</h2>
      <p className="muted">
        The tool-calling agent on scripted scenarios, baseline against final. The gates were set
        after the runs, at the worst repeat of the final run, so they guard against regression.
      </p>
      {bundle.sets.map((set) => (
        <div key={set.id}>
          <SetTable set={set} />
          <SetGates set={set} />
        </div>
      ))}
      <h3>What limits these results</h3>
      <ul className="caveats">
        {ACTION_CAVEATS.map((caveat) => (
          <li key={caveat}>{caveat}</li>
        ))}
      </ul>
    </section>
  );
}
