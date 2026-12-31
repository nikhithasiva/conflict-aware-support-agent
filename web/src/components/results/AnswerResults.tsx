import type { Report, WebBundle } from "../../types/WebBundle";
import { metricCellText, metricKeys } from "../../lib/bundle";
import { pipelineLabel } from "../../lib/vocabulary";
import { GatesTable } from "./GatesTable";
import { MetricName } from "./MetricName";

function MetricsTable({ bundle }: { bundle: WebBundle }) {
  const pipelines = Object.entries(bundle.report.pipelines).sort(([a], [b]) => b.localeCompare(a));
  const columns = pipelines.flatMap(([pipeline, report]) =>
    report.repeats.map((repeat) => ({ pipeline, repeat })),
  );
  if (columns.length === 0) return <p className="empty">The report is empty: no results yet.</p>;
  return (
    <div className="table-wrap">
      <table className="metrics">
        <caption>Answering questions: counts per run</caption>
        <thead>
          <tr>
            <th scope="col" rowSpan={2}>
              What was counted
            </th>
            {pipelines.map(([pipeline, report]) => (
              <th scope="colgroup" key={pipeline} colSpan={report.repeats.length}>
                {pipelineLabel(pipeline)}
              </th>
            ))}
          </tr>
          <tr>
            {columns.map(({ pipeline, repeat }) => (
              <th scope="col" key={`${pipeline}-${repeat.repeat}`}>
                Run {repeat.repeat}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {metricKeys(bundle).map((key) => (
            <tr key={key}>
              <th scope="row">
                <MetricName metric={key} />
              </th>
              {columns.map(({ pipeline, repeat }) => (
                <td key={`${pipeline}-${repeat.repeat}`}>
                  {metricCellText(key, repeat.metrics[key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CostTable({ report }: { report: Report }) {
  return (
    <div className="table-wrap">
      <table>
        <caption>Median notional cost and time per ticket</caption>
        <thead>
          <tr>
            <th scope="col">Who</th>
            <th scope="col">Notional cost (USD)</th>
            <th scope="col">Time (seconds)</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(report.pipelines).map(([pipeline, pipelineReport]) => (
            <tr key={pipeline}>
              <th scope="row">{pipelineLabel(pipeline)}</th>
              <td>${pipelineReport.median_cost_usd.toFixed(4)}</td>
              <td>{(pipelineReport.median_latency_ms / 1000).toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AnswerResults({ bundle }: { bundle: WebBundle }) {
  const { report } = bundle;
  return (
    <section className="card" aria-labelledby="answer-results-heading">
      <h3 id="answer-results-heading">Answering questions</h3>
      <p className="muted">The plain bot against the conflict-aware agent on the same tickets.</p>
      <MetricsTable bundle={bundle} />
      <details>
        <summary>Cost, speed and pass marks</summary>
        <CostTable report={report} />
        <p className="muted small">
          Cost is the figure Claude Code reports for each call; the runs used a subscription, so it
          was not billed.
        </p>
        <GatesTable caption="Pass marks (gates)" gates={report.gates} />
      </details>
    </section>
  );
}
