import type { ActionsBundle } from "../../types/ActionsBundle";
import type { Report } from "../../types/WebBundle";

export function TechnicalDetails({ report, actions }: { report: Report; actions?: ActionsBundle }) {
  return (
    <details className="card">
      <summary>Technical details</summary>
      <dl className="meta">
        <dt>Commit (answering runs)</dt>
        <dd>{report.commit}</dd>
        <dt>Data split</dt>
        <dd>{report.split}</dd>
        <dt>Test runs so far</dt>
        <dd>{report.test_runs_so_far}</dd>
        <dt>Pipelines compared</dt>
        <dd>{Object.keys(report.pipelines).join(", ")}</dd>
        {actions?.sets.map((set) => (
          <div className="meta-pair" key={set.id}>
            <dt>{set.label} commits</dt>
            <dd>
              baseline {set.baseline.commit}, final {set.final.commit}
            </dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
