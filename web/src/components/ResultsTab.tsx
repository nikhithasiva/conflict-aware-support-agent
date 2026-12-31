import type { ActionsBundle } from "../types/ActionsBundle";
import type { Report } from "../types/WebBundle";
import type { WebBundle } from "../types/WebBundle";
import {
  AGENT_PIPELINE,
  falseEscalationCount,
  metricCellText,
  metricKeys,
  metricLabel,
} from "../lib/bundle";
import { ActionsResults } from "./actions/ActionsResults";

interface Column {
  pipeline: string;
  repeat: number;
}

function columnsOf(report: Report): Column[] {
  return Object.entries(report.pipelines).flatMap(([pipeline, pipelineReport]) =>
    pipelineReport.repeats.map((repeat) => ({ pipeline, repeat: repeat.repeat })),
  );
}

function Headline({ report }: { report: Report }) {
  const repeats = report.pipelines[AGENT_PIPELINE]?.repeats ?? [];
  if (repeats.length === 0) return null;
  return (
    <section className="headline" aria-label="Headline numbers for the agent">
      <div>
        <h3>Contradictions caught (agent)</h3>
        <ul>
          {repeats.map((repeat) => {
            const count = repeat.metrics.contradictions_caught;
            return (
              <li key={repeat.repeat}>
                Run {repeat.repeat}:{" "}
                <strong>{count ? `${count.passed} of ${count.total}` : "n/a"}</strong>
              </li>
            );
          })}
        </ul>
      </div>
      <div>
        <h3>False escalations (agent)</h3>
        <ul>
          {repeats.map((repeat) => {
            const count = repeat.metrics.answerable_not_escalated;
            return (
              <li key={repeat.repeat}>
                Run {repeat.repeat}:{" "}
                <strong>
                  {count ? `${falseEscalationCount(count)} of ${count.total}` : "n/a"}
                </strong>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}

function MetricsTable({ bundle, columns }: { bundle: WebBundle; columns: Column[] }) {
  const keys = metricKeys(bundle);
  const { pipelines } = bundle.report;
  return (
    <div className="table-wrap">
      <table>
        <caption>Counts per metric (passed/total; false escalations as count/total)</caption>
        <thead>
          <tr>
            <th scope="col">Metric</th>
            {columns.map((column) => (
              <th scope="col" key={`${column.pipeline}-${column.repeat}`}>
                {column.pipeline} run {column.repeat}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => (
            <tr key={key}>
              <th scope="row">{metricLabel(key)}</th>
              {columns.map((column) => {
                const repeat = pipelines[column.pipeline].repeats.find(
                  (candidate) => candidate.repeat === column.repeat,
                );
                return (
                  <td key={`${column.pipeline}-${column.repeat}`}>
                    {metricCellText(key, repeat?.metrics[key])}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MedianTable({ report }: { report: Report }) {
  return (
    <>
    <table>
      <caption>Median notional cost and latency per ticket</caption>
      <thead>
        <tr>
          <th scope="col">Pipeline</th>
          <th scope="col">Median notional cost (USD)</th>
          <th scope="col">Median latency (ms)</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(report.pipelines).map(([pipeline, pipelineReport]) => (
          <tr key={pipeline}>
            <th scope="row">{pipeline}</th>
            <td>${pipelineReport.median_cost_usd.toFixed(4)}</td>
            <td>{Math.round(pipelineReport.median_latency_ms)}</td>
          </tr>
        ))}
      </tbody>
    </table>
    <p className="muted cost-note">
      Cost is the figure Claude Code reports for each call; the runs used a subscription, so it was
      not billed.
    </p>
    </>
  );
}

function GatesTable({ report }: { report: Report }) {
  if (report.gates.length === 0) return <p className="empty">No gates were evaluated.</p>;
  return (
    <table>
      <caption>Gate results</caption>
      <thead>
        <tr>
          <th scope="col">Gate</th>
          <th scope="col">Pipeline</th>
          <th scope="col">Threshold</th>
          <th scope="col">Observed</th>
          <th scope="col">Result</th>
        </tr>
      </thead>
      <tbody>
        {report.gates.map((gate) => (
          <tr key={`${gate.pipeline}-${gate.gate}`}>
            <th scope="row">{gate.gate}</th>
            <td>{gate.pipeline}</td>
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

export function ResultsTab({ bundle, actions }: { bundle: WebBundle; actions?: ActionsBundle }) {
  const { report } = bundle;
  const columns = columnsOf(report);
  return (
    <div className="results">
      <h2>Results</h2>
      <Headline report={report} />
      {columns.length === 0 ? (
        <p className="empty">The report is empty: no pipeline results yet.</p>
      ) : (
        <>
          <MetricsTable bundle={bundle} columns={columns} />
          <MedianTable report={report} />
        </>
      )}
      <GatesTable report={report} />
      <dl className="meta">
        <dt>Commit</dt>
        <dd>{report.commit}</dd>
        <dt>Split</dt>
        <dd>{report.split}</dd>
        <dt>Test runs so far</dt>
        <dd>{report.test_runs_so_far}</dd>
      </dl>
      {actions && <ActionsResults bundle={actions} />}
    </div>
  );
}
